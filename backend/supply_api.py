from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from db import session
from models import Asset, Dependency, Organisation, SupplyRun
from intelligence import ensure
from public_advisories import digest
from supply import assemble
from observations import ROOT
import json
import pipeline

router=APIRouter(prefix="/supply",tags=["Synthetic supply chain"])


class Request(BaseModel):
    model_config=ConfigDict(extra="forbid")
    fixture: Literal["supply-v1"]


@router.post("/runs")
def process(body: Request, db: Session=Depends(session)):
    pipeline.require_seed(db)
    inventory = pipeline.inventory(db)
    pipeline.require(inventory, "Process component inventory before importing the fictional supply chain.")
    snapshot = assemble("demo", inventory["products"], inventory["decisions"], inventory["records"])
    snapshot["inventory_hash"] = digest(inventory["products"])
    snapshot["register"] = json.loads((ROOT/"datasets/synthetic/criticality.json").read_text())
    db.execute(text("SELECT pg_advisory_xact_lock(502605)"))
    assets={a.hostname:a for a in db.scalars(select(Asset).filter_by(synthetic=True))}
    for node in snapshot["nodes"]:
        if node["kind"]=="Asset":
            if node["label"] not in assets:
                raise HTTPException(409,"Seed the original demo first")
            node["asset_id"]=str(assets[node["label"]].id)
    link=db.scalar(select(Dependency).filter_by(synthetic=True,
        consumer_id=assets["www.violet.example"].id,provider_id=assets["payments.vendor.example"].id))
    if not link:
        raise HTTPException(409,"Original payment dependency missing")
    for edge in snapshot["edges"]:
        if edge["id"]=="web~pay":
            edge["dependency_id"]=str(link.id)
    org=db.scalar(select(Organisation).filter_by(name="Synthetic Violet Bank",synthetic=True))
    pipeline.require(org, "Seed the fictional organization before importing dependencies.")
    for provider in snapshot["providers"]:
        record=ensure(db,Organisation,dict(name=provider["label"]),synthetic=True)
        if not record.synthetic:
            raise HTTPException(409,"Expected synthetic organisation")
        provider["organisation_id"]=str(record.id)
    run=ensure(db,SupplyRun,dict(digest=digest(snapshot)),organisation_id=org.id,
               synthetic=True,snapshot=snapshot)
    result=dict(id=run.id,digest=run.digest,created=run.created_at)
    db.commit()
    return result


@router.get("/runs")
def history(db: Session=Depends(session)):
    return [dict(id=r.id,digest=r.digest,created=r.created_at) for r in db.scalars(
        select(SupplyRun).filter_by(synthetic=True).order_by(SupplyRun.created_at.desc()))]


@router.get("/graph")
def graph(db: Session=Depends(session)):
    return pipeline.supply(db)


@router.get("/providers")
def providers(data=Depends(graph)):
    return data.get("providers",[])


@router.get("/providers/{key}")
def provider(key:str,data=Depends(graph)):
    for row in providers(data):
        if row["id"]==key:
            return dict(**row,paths=[p for p in data["dependencies"] if key in (p["root"],p["target"])],
                        impacts=[i for i in data["impacts"] if key in i["path"]])
    raise HTTPException(404,"Unknown fictional provider")


@router.get("/dependencies")
def paths(root:str=Query(pattern="^[a-z0-9]{1,24}$"),depth:int=Query(6,ge=1,le=6),data=Depends(graph)):
    if root not in {n["id"] for n in data.get("nodes",[])}:
        raise HTTPException(404,"Unknown record")
    return [p for p in data["dependencies"] if p["root"]==root and p["depth"]<=depth]


@router.get("/components")
def components(data=Depends(graph)):
    return [dict(**n,relationships=[e for e in data["edges"] if n["id"] in (e["source"],e["target"])])
            for n in data.get("nodes",[]) if n["kind"]=="Component"]


@router.get("/impacts")
def impacts(status:Literal["Potential impact","Review required"]|None=None,data=Depends(graph)):
    return [i for i in data.get("impacts",[]) if not status or i["status"]==status]
