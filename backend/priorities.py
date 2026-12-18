"""Read-only evidence aggregation and manual analyst state for the sealed demo."""
from datetime import datetime,timezone
from copy import deepcopy
import pipeline
from typing import Literal
from uuid import UUID

from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict
from sqlalchemy import select,text
from sqlalchemy.orm import Session

import catalog_api
import discovery
from attribution import ownership
from component_lab import package_decision
from db import session
from models import Asset,Evidence,PriorityFinding
from public_advisories import digest
from risk_policy import POLICY,IMPORTANCE,assess
from threats import snapshots

router=APIRouter(prefix="/priorities")


class Run(BaseModel):
    model_config=ConfigDict(extra="forbid")
    fixture:Literal["violet-v1"]


class Review(BaseModel):
    model_config=ConfigDict(extra="forbid")
    status:Literal["Open","Under review","Acknowledged","Resolved"]


def sources(db):
    history=snapshots(db,"public-v1")
    graph = pipeline.supply(db) or dict(nodes=[], edges=[], dependencies=[], providers=[])
    feed = history[-1].sources["feed"] if history else dict(records=[])
    return feed, graph, history


def ready(db):
    feed, graph, history = sources(db)
    steps = pipeline.missing(db, graph, feed)
    pipeline.require(not steps, "Before assessment, " + ", then ".join(steps) + ".")
    return feed, graph, history


def calculate(db):
    feed,graph,history=ready(db)
    importance=graph["register"]
    services={n["id"]:n["label"] for n in graph["nodes"] if n["kind"]=="Service"}
    providers={p["id"]:p["label"] for p in graph["providers"]}
    sites={s.hostname:s for s in catalog_api.websites(db=db) if s.synthetic}
    assets={a.hostname:a for a in db.scalars(select(Asset).filter_by(synthetic=True))}
    attribution=discovery.decisions(db)
    environments=catalog_api.classifications(db)
    inventory = pipeline.inventory(db)
    components = inventory["products"]
    observations={str(e.id):dict(source=e.source,at=e.observed_at.isoformat(),provenance=e.provenance,
                  original=e.observation) for e in db.scalars(select(Evidence).filter_by(synthetic=True))}
    supply_hash = digest(graph)
    results={}

    def add(host,key,category,action,evidence,ids=(),state="Not applicable",service=None,
            importance_level=None,rating=None,advisory=None,paths=None,gaps=None):
        asset=assets.get(host)
        site=sites.get(host)
        owner=attribution.get(asset.id) if asset else None
        context=site.model_dump(mode="json") if site else None
        level=importance_level or importance["sites"].get(site.service if site else "","Unknown")
        evidence.update(website=context,ownership=owner.model_dump(mode="json") if owner else
            ownership(asset) if asset else "unknown",environment=environments.get(asset.id) if asset else None,
            register=importance,records={str(i):observations[str(i)] for i in set(ids)|set(site.evidence if site else [])
                                        if str(i) in observations})
        rating=rating or dict(policy=POLICY,score=None,band="Review required",interval=None,factors=[],missing=[])
        missing=sorted(set((gaps or [])+rating["missing"]))
        if level=="Unknown" and "Criticality" not in missing:
            missing.append("Business importance")
        results[digest(key)]=dict(host=host,category=category,service=service or (site.service if site else "Unknown"),
            importance=level,applicability=state,advisory=advisory,remediation=action,
            evidence=evidence,paths=paths or [],gaps=missing,
            confidence="Limited" if missing or state!="Affected" else "Declared · runtime unverified",**rating)

    for cid,(row,tech) in components.items():
        host=row["host"]
        site=sites.get(host)
        paths=[dict(**p,service=services[p["root"]],importance=importance["services"].get(p["root"],"Unknown"),
                    providers=[providers[k] for k in p["path"] if k in providers])
               for p in graph["dependencies"] if p["root"] in services and p["target"]==cid]
        confirmed=[p for p in paths if not p["gaps"]]
        primary=max(confirmed,key=lambda p:IMPORTANCE[p["importance"]] or -1,default=None)
        level=primary["importance"] if primary else importance["sites"].get(site.service if site else "","Unknown")
        for record in feed["records"]:
            if not tech["purl"] or record["purl"]!=tech["purl"]:
                continue
            decision=package_decision(row,tech,record)
            state=decision["state"]
            score=assess(state,(record.get("nvd",{}).get("cvss") or {}).get("score"),
                record.get("epss",{}).get("probability"),record.get("kev",{}).get("listed"),
                site.exposure if site else "unknown",level,len(confirmed) if confirmed else None)
            cve=record["id"]
            changes=[dict(category=e["category"],previous=e["previous"],current=e["current"],source=e["source"])
                     for snap in history for e in snap.sources["changes"] if e["advisory"]==cve]
            action="Verify the installed release, deployment and supplier patch evidence before deciding applicability."
            category="Applicability review"
            if state=="Affected":
                action=f"OSV {record['alias']} lists {decision['fixed']} as the fixed release for this interval. Confirm a supported upgrade with the maintainer, test it and verify the deployed version."
                category="Affected software"
            elif state=="Unaffected":
                action="Outside the recorded upstream interval. Retain the evidence and check again if the release changes."
                category="Unaffected record"
            add(host,[cid,cve],category,action,dict(component=row,technology=tech,decision=decision,
                public=record,changes=changes, snapshot_id=str(history[-1].id),
                supply_hash=supply_hash, baseline=inventory["decisions"].get((cid,cve))),
                ids=[tech["evidence_id"]],state=state,service=primary and primary["service"],
                importance_level=level,rating=score,advisory=cve,paths=paths,
                gaps=decision["missing"]+decision["conflicts"]+tech["gaps"])
    for host,asset in assets.items():
        d=attribution.get(asset.id)
        if d and d.shadow:
            add(host,["shadow",host],"Shadow asset","Confirm the responsible owner and reconcile the service register.",
                {},d.supporting,gaps=["Inventory registration"])
    for site in sites.values():
        if site.nonproduction_exposure:
            add(site.hostname,["site",str(site.id)],"Exposed non-production",
                "Confirm the intended audience and review access restrictions with the service owner.",
                {},site.evidence,gaps=["Intended audience"])
    for op in catalog_api.operations(db):
        if op.synthetic and op.status=="Observed only":
            add(op.hostname,["operation",str(op.id)],"Undocumented API",
                "Confirm the observed operation with the API owner and reconcile the specification.",
                dict(operation=op.model_dump(mode="json")),[o.evidence for o in op.observations],
                gaps=["API declaration"])
    return results


def persist(db,rows):
    existing={r.identity:r for r in db.scalars(select(PriorityFinding).filter_by(synthetic=True))}
    timestamp=datetime.now(timezone.utc).isoformat()
    for key,item in rows.items():
        row=existing.pop(key,None)
        if not row:
            row=PriorityFinding(identity=key,synthetic=True,status="Open",history=[],active=True)
            db.add(row)
        row.active=True
        signature=digest(item)
        if not row.history or row.history[-1]["hash"]!=signature:
            row.history=[*row.history,dict(**deepcopy(item),hash=signature,calculated=timestamp)]
            if len(row.history)>1 and row.history[-2]["applicability"]!="Affected" and item["applicability"]=="Affected":
                row.status="Open"
    for row in existing.values():
        row.active=False
    db.flush()


@router.post("/runs")
def run(body:Run,db:Session=Depends(session)):
    db.execute(text("SELECT pg_advisory_xact_lock(702607)"))
    rows=calculate(db)
    persist(db,rows)
    db.commit()
    return {"count":len(rows)}


@router.get("")
def queue(db:Session=Depends(session)):
    rows=[]
    for row in db.scalars(select(PriorityFinding).filter_by(active=True,synthetic=True)):
        item=row.history[-1]
        rows.append(dict(id=row.id,status=row.status,**{k:v for k,v in item.items()
                        if k not in ("paths","evidence","factors","policy")}))
    return sorted(rows,key=lambda r:(r["score"] is None,r["band"]=="Not applicable",
                                    -(r["score"] or 0),r["host"],r["advisory"] or ""))


@router.get("/summary")
def summary(db:Session=Depends(session)):
    feed,graph,history=sources(db)
    return dict(missing=pipeline.missing(db,graph,feed),
                websites=len(catalog_api.websites(db=db)),operations=len(catalog_api.operations(db)),
                providers=len(graph["providers"]),advisories=len(feed["records"]),
                open_reviews=sum(r["status"]!="Resolved" and r["band"]!="Not applicable" for r in queue(db)))


@router.get("/{key}")
def detail(key:UUID,db:Session=Depends(session)):
    row=db.get(PriorityFinding,key)
    if not row or not row.synthetic:
        raise HTTPException(404)
    return dict(id=row.id,status=row.status,history=row.history)


@router.post("/{key}")
def review(key:UUID,body:Review,db:Session=Depends(session)):
    row=db.get(PriorityFinding,key)
    if not row or not row.synthetic:
        raise HTTPException(404)
    row.status=body.status
    db.commit()
    return body
