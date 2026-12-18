from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select,text
from sqlalchemy.orm import Session

from db import session
from models import AdvisorySnapshot, IntelligenceAlert
from public_advisories import digest
from threat_feed import baseline, collect
import pipeline
from threat_changes import demonstration_changes, changes, captured, replay

router=APIRouter(prefix="/threats")


class Command(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action: Literal["Load cache","Sync providers","Controlled replay"]


class Review(BaseModel):
    model_config=ConfigDict(extra="forbid")
    status: Literal["Open","Acknowledged","Reviewed"]


def snapshots(db,series):
    return list(db.scalars(select(AdvisorySnapshot).where(
        AdvisorySnapshot.sources["series"].astext==series).order_by(
        AdvisorySnapshot.created_at,AdvisorySnapshot.sources["sequence"].as_integer())))


def save(db,data,previous,sequence):
    key=digest(data)
    if db.scalar(select(AdvisorySnapshot.id).filter_by(digest=key)):
        return
    synthetic=data["series"]=="replay-v1"
    events = []
    if previous:
        events = demonstration_changes(previous,data) if synthetic else changes(
            previous,data,graph=pipeline.require_supply(db),components=pipeline.inventory(db)["products"])
    snap=AdvisorySnapshot(digest=key,synthetic=synthetic,sources=dict(
        series=data["series"],sequence=sequence,feed=data,changes=events))
    db.add(snap)
    db.flush()
    for event in events:
        if event["relevant"]:
            db.add(IntelligenceAlert(fingerprint=event["fingerprint"],snapshot_id=snap.id,
                                     event=event,status="Open",synthetic=synthetic))
    db.flush()


@router.post("/runs")
def process(body:Command,db:Session=Depends(session)):
    series=refresh(body,db)
    db.commit()
    return dict(series=series)


def refresh(body,db):
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(602606)")):
        raise HTTPException(409,"Refresh already running")
    synthetic=body.action=="Controlled replay"
    if not synthetic:
        pipeline.require_supply(db)
    series="replay-v1" if synthetic else "public-v1"
    history=snapshots(db,series)
    if not history:
        first,second=replay() if synthetic else (baseline(),captured())
        save(db,first,None,0)
        save(db,second,first,1)
        history=snapshots(db,series)
    if body.action=="Sync providers":
        previous=history[-1].sources["feed"]
        save(db,collect(previous),previous,len(history))
    return series


@router.get("")
def inventory(series:Literal["public-v1","replay-v1"]="public-v1",db:Session=Depends(session)):
    history=snapshots(db,series)
    if not history:
        return {}
    alerts=list(db.scalars(select(IntelligenceAlert).where(
        IntelligenceAlert.synthetic.is_(series=="replay-v1")).order_by(IntelligenceAlert.created_at.desc())))
    feed=history[-1].sources["feed"]
    trends={}
    for snap in history:
        for r in snap.sources["feed"]["records"]:
            if r.get("epss"):
                point=r["epss"]
                trends.setdefault(r["id"],{})[point["date"]]=point["probability"]
    return dict(feed=feed,trends=trends,
        snapshots=[dict(hash=s.digest,created=s.sources["feed"]["created"],origin=s.sources["feed"]["origin"],
                        outcomes=s.sources["feed"]["sources"]) for s in reversed(history)],
        changes=[e for s in reversed(history) for e in s.sources["changes"]],
        alerts=[dict(id=a.id,created=a.created_at,status=a.status,**a.event) for a in alerts])


@router.post("/alerts/{key}")
def update(key:UUID,body:Review,db:Session=Depends(session)):
    alert=db.get(IntelligenceAlert,key)
    if not alert:
        raise HTTPException(404,"Unknown alert")
    alert.status=body.status
    db.commit()
    return body
