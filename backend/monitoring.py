"""Manual or opt-in local monitoring. PostgreSQL owns the schedule and lock."""
from contextlib import asynccontextmanager
from datetime import datetime,timedelta,timezone
import logging
from threading import Event,Thread
from typing import Literal
from uuid import UUID

from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,text
from sqlalchemy.orm import Session

import pipeline
import catalog_api,discovery,priorities,threats
from component_lab import package_decision
from db import engine,session
from models import (Asset,Evidence,MonitorSchedule,MonitorRun,MonitorEvent,IntelligenceAlert,
                    PriorityFinding)
from monitor_delta import compare,observation,mark_stale,replay
from public_advisories import digest

router=APIRouter(prefix="/monitoring")
DEFAULT=dict(enabled=False,external=False,seconds=3600,next=None,last=None,last_sync=None)
log=logging.getLogger(__name__)


class Settings(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    enabled:bool
    external:bool
    seconds:int=Field(ge=10,le=604800)


class Command(BaseModel):
    model_config=ConfigDict(extra="forbid")
    mode:Literal["Manual","Controlled replay"]


def config(db):
    return db.scalar(select(MonitorSchedule).filter_by(name="local"))


def lock(db):
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(802608)")):
        raise HTTPException(409,"Monitoring already running")


@router.post("/settings")
def configure(body:Settings,db:Session=Depends(session)):
    if body.enabled:
        priorities.ready(db)
    lock(db)
    job=config(db)
    if not job:
        job=MonitorSchedule(name="local",synthetic=True,settings=DEFAULT)
        db.add(job)
    now=datetime.now(timezone.utc)
    values={**job.settings,**body.model_dump(),"next":(now+timedelta(seconds=body.seconds)).isoformat()
            if body.enabled else None}
    job.settings=values
    db.commit()
    return values


def observe(db,now):
    feed,graph,history=priorities.ready(db)
    rows={}
    def add(kind,key,value,source,stamp):
        rows[kind+":"+key]=observation(value,str(source),stamp)
    supply_hash = digest(graph)
    add("Supply", "snapshot", supply_hash, supply_hash, graph["observed"])
    add("Feed", "snapshot", str(history[-1].id), history[-1].digest, feed["created"])
    owners=discovery.decisions(db)
    environments=catalog_api.classifications(db)
    for a in db.scalars(select(Asset).filter_by(synthetic=True)):
        owner=owners.get(a.id)
        add("Asset",a.hostname,dict(tracked=a.tracked,owner=owner.classification if owner else str(a.owner_id)),
            a.id,a.created_at.isoformat())
        add("Environment",a.hostname,environments.get(a.id,{}).get("environment",a.environment),
            a.id,a.created_at.isoformat())
    for e in db.scalars(select(Evidence).filter_by(synthetic=True,evidence_type="fixture-observation")):
        add("Infrastructure",str(e.id),e.observation,e.provenance,e.observed_at.isoformat())
    for s in catalog_api.websites(db=db):
        if s.synthetic:
            add("Website",s.hostname,s.exposure,s.evidence,s.last_seen.isoformat())
    for o in catalog_api.operations(db):
        if o.synthetic:
            add("API",str(o.id),[o.operation,o.status,o.authentication,o.issues],o.api_id,
                max((r.at.isoformat() for r in o.observations),default=None))
    components=pipeline.inventory(db).get("products", {})
    for cid,(row,tech) in components.items():
        add("Component",cid,[tech["purl"],tech["version"],tech["verification"]],tech["evidence_id"],row["observed"])
    for edge in graph["edges"]:
        if edge["relation"]!="Advisory":
            add("Dependency",edge["id"],edge["state"],edge["evidence"][0]["id"],graph["observed"])
    for r in feed["records"]:
        for kind,provider,value in (("Advisory","osv",[r["modified"],r["ranges"],r.get("withdrawn"),r.get("fixes"),r.get("nvd")]),
                                    ("EPSS","epss",r.get("epss",{}).get("probability")),
                                    ("KEV","kev",r.get("kev",{}).get("listed"))):
            meta=r["as_of"].get(provider)
            if meta:
                add(kind,r["id"],value,meta["sha256"],meta["retrieved"])
        for cid,(row,tech) in components.items():
            if tech["purl"]==r["purl"]:
                add("Applicability",cid+" / "+r["id"],package_decision(row,tech,r)["state"],
                    r["alias"],r["modified"])
    mark_stale(rows,now)
    return rows,feed


def process(db,mode,settings,now):
    if mode=="Controlled replay":
        old,new=replay()
        return new,compare(old,new,mode),False,{}
    synced=False
    if (mode=="Scheduled" and settings["external"] and
        (not settings["last_sync"] or now-datetime.fromisoformat(settings["last_sync"])>=timedelta(hours=1))):
        threats.refresh(threats.Command(action="Sync providers"),db)
        synced=True
    last=db.scalar(select(MonitorRun).where(MonitorRun.details["finished"].astext.is_not(None),
        MonitorRun.details["mode"].astext!="Controlled replay",
        MonitorRun.details["status"].astext!="Failed").order_by(MonitorRun.created_at.desc()).limit(1))
    old=last.snapshot if last else {}
    new,feed=observe(db,now)
    changed=not last or any(k for k in set(new)|set(old) if not k.startswith(("Priority:","Stale:")) and
        new.get(k,{}).get("value")!=old.get(k,{}).get("value"))
    if changed:
        db.execute(text("SELECT pg_advisory_xact_lock(702607)"))
        priorities.persist(db,priorities.calculate(db))
    for r in db.scalars(select(PriorityFinding).filter_by(active=True,synthetic=True)):
        item=r.history[-1]
        new["Priority:"+str(r.id)]=observation([item["band"],item["score"],item["interval"]],
                                               item["hash"],item["calculated"])
    events=compare(old,new,"Fictional inventory",initial=not last)
    # Only Phase 6 owns the actionable public alerts. Keep the monitor delta as context.
    for event in events:
        if event["origin"]=="Public intelligence":
            event["relevant"]=False
    return new,events,synced,dict(
        recalculated=changed,source_time=min(s["retrieved"] for r in feed["records"] for s in r["as_of"].values()),
        failures=[k for k,s in feed["sources"].items() if s["status"]!="ok"])


def execute(db,mode):
    lock(db)
    job=config(db)
    settings=job.settings if job else DEFAULT
    now=datetime.now(timezone.utc)
    if mode=="Scheduled" and (not settings["enabled"] or datetime.fromisoformat(settings["next"])>now):
        return None
    if mode != "Controlled replay":
        priorities.ready(db)
    details=dict(mode=mode,started=now.isoformat(),status="Completed",events=0)
    run=MonitorRun(synthetic=True,created_at=now,details=details,snapshot={})
    db.add(run)
    db.flush()
    synced=False
    try:
        with db.begin_nested():
            snapshot,events,synced,info=process(db,mode,settings,now)
            run.snapshot=snapshot
            for event in events:
                key=digest([event] if mode=="Controlled replay" else [str(run.id),event])
                if not db.scalar(select(MonitorEvent.id).filter_by(fingerprint=key)):
                    db.add(MonitorEvent(synthetic=True,run_id=run.id,fingerprint=key,details=event,status="Open"))
                    details["events"]+=1
            details.update(info,records=len(snapshot),hash=digest(snapshot))
            if info.get("failures"):
                details["status"]="Cached fallback"
    except Exception as exc:
        log.exception("Monitoring transaction rolled back")
        synced=False
        details.update(status="Failed",error=type(exc).__name__,events=0)
    end=datetime.now(timezone.utc)
    run.details={**details,"finished":end.isoformat()}
    result=run.details
    if mode!="Controlled replay":
        if not job:
            job=MonitorSchedule(name="local",synthetic=True,settings=DEFAULT)
            db.add(job)
        job.settings={**settings,"last":end.isoformat(),
            "last_sync":end.isoformat() if synced else settings["last_sync"],
            "next":(end+timedelta(seconds=settings["seconds"])).isoformat() if mode=="Scheduled" else settings["next"]}
    db.commit()
    return result


@router.post("/runs")
def manual(body:Command,db:Session=Depends(session)):
    return execute(db,body.mode)


@router.get("")
def dashboard(db:Session=Depends(session)):
    job=config(db)
    events=[dict(id=e.id,created=e.created_at,status=e.status,**e.details)
            for e in db.scalars(select(MonitorEvent).order_by(MonitorEvent.created_at.desc()))]
    for alert in db.scalars(select(IntelligenceAlert).filter_by(synthetic=False)):
        a=alert.event
        events.append(dict(id=alert.id,created=alert.created_at,kind=a["category"],entity=a["advisory"],
            previous=a["previous"],current=a["current"],origin="Public alert",source=a["source"],
            relevant=True,uncertainty="Public change. Local exposure unverified.",status=alert.status))
    runs=[dict(id=r.id,**r.details) for r in db.scalars(select(MonitorRun).order_by(
        MonitorRun.created_at.desc()).limit(50))]
    return dict(settings=job.settings if job else DEFAULT,runs=runs,
                events=sorted(events,key=lambda x:x["created"],reverse=True))


@router.post("/events/{key}")
def review(key:UUID,body:threats.Review,db:Session=Depends(session)):
    event=db.get(MonitorEvent,key)
    if not event:
        return threats.update(key,body,db)
    event.status=body.status
    db.commit()
    return body


def poll(stop):
    while not stop.wait(2):
        try:
            with Session(engine) as db:
                job=config(db)
                if job and job.settings["enabled"] and datetime.fromisoformat(job.settings["next"])<=datetime.now(timezone.utc):
                    db.expire_all()
                    execute(db,"Scheduled")
        except HTTPException:
            continue
        except Exception:
            log.exception("Scheduler will retry")


@asynccontextmanager
async def lifespan(app):
    stop=Event()
    worker=Thread(target=poll,args=(stop,),daemon=True)
    if not app.dependency_overrides:
        worker.start()
    try:
        yield
    finally:
        stop.set()
        if worker.is_alive():
            worker.join(timeout=8)
