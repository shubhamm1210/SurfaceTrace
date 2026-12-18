from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

import pipeline
from catalog import process_catalog
from catalog_formats import Env, Protocol
from db import session
from models import Asset, Website, ServiceAPI, ApiOperation, EnvironmentResult, InventoryRun

router = APIRouter(prefix="/inventory", tags=["Synthetic service inventory"])


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture: Literal["services-v1"]


class Run(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: AwareDatetime
    synthetic: bool
    processed: int
    added: int
    duplicates: int
    errors: list[str]
    status: Literal["completed","partial","failed"]


class Decision(BaseModel):
    environment: Env
    confidence: str
    reason: str
    conflicts: list[str]
    missing: list[str]
    evidence: list[UUID]
    signals: dict[str,list[str]]


class Classification(Decision):
    asset_id: UUID
    hostname: str
    synthetic: bool


class Resource(BaseModel):
    id: UUID
    name: str
    asset_id: UUID
    hostname: str
    environment: Env
    synthetic: bool


class Site(Resource):
    service: str
    documented: bool | None
    exposure: Literal["external","internal","unknown"]
    nonproduction_exposure: bool
    source: str
    first_seen: AwareDatetime
    last_seen: AwareDatetime
    evidence: list[UUID]


class API(Resource):
    protocol: Protocol
    base_url: str


class Observation(BaseModel):
    source: str
    version: str
    auth: str | None
    scope: str
    at: AwareDatetime
    evidence: UUID
    provenance: str


class Operation(API):
    api_id: UUID
    operation: str
    status: Literal["Matched","Documented only","Observed only"]
    authentication: str
    runtime: Literal["Unknown"]
    issues: list[str]
    observations: list[Observation]


@router.post("/runs", response_model=Run)
def start(body: Request, db: Session = Depends(session)):
    db.execute(text("SELECT pg_advisory_xact_lock(70012026)"))
    pipeline.require_seed(db)
    try:
        run = process_catalog(db)
        pipeline.require(run.status == "completed", "Check catalogue records and seed missing fictional assets.")
        db.commit()
        return run
    except (OSError, ValueError):
        db.rollback()
        raise HTTPException(422, "Invalid local catalogue")


@router.get("/runs", response_model=list[Run])
def runs(db: Session = Depends(session)):
    return db.scalars(select(InventoryRun).order_by(InventoryRun.created_at.desc())).all()


def classifications(db):
    return {r.asset_id:r.decision for r in db.scalars(select(EnvironmentResult))}


@router.get("/environments")
def environments(db: Session = Depends(session)) -> list[Classification]:
    return [Classification(asset_id=a.id, hostname=a.hostname, synthetic=a.synthetic, **r.decision)
            for a,r in db.execute(select(Asset, EnvironmentResult).join(EnvironmentResult)
                                 .order_by(Asset.hostname))]


@router.get("/environments/{asset_id}")
def explanation(asset_id: UUID, db: Session = Depends(session)) -> Classification:
    return find(environments(db), "asset_id", asset_id)


def find(rows, key, value):
    for row in rows:
        if getattr(row, key) == value:
            return row
    raise HTTPException(404, "Unknown catalogue identity")


def resources(db, model):
    for obj, host, result in db.execute(select(model, Asset, EnvironmentResult)
            .join(Asset, model.asset_id == Asset.id)
            .join(EnvironmentResult, EnvironmentResult.asset_id == Asset.id)
            .order_by(model.name, Asset.hostname)):
        yield obj, dict(id=obj.id, name=obj.name, asset_id=host.id, hostname=host.hostname,
                        synthetic=obj.synthetic, environment=result.decision["environment"])


@router.get("/websites")
def websites(environment: Env | None = None, db: Session = Depends(session)) -> list[Site]:
    result = []
    for obj, fields in resources(db, Website):
        env = fields["environment"]
        if environment and env != environment:
            continue
        exposed = obj.details["exposure"] == "external" and env not in ("unknown","production")
        result.append(Site(**fields, **obj.details, nonproduction_exposure=exposed))
    return result


def services(db):
    return [API(**fields, protocol=obj.protocol,
                base_url="https://" + fields["hostname"] + obj.base_path)
            for obj,fields in resources(db, ServiceAPI)]


@router.get("/apis")
def apis(protocol: Protocol | None = None, db: Session = Depends(session)) -> list[API]:
    return [a for a in services(db) if not protocol or a.protocol == protocol]


@router.get("/apis/{api_id}")
def api_detail(api_id: UUID, db: Session = Depends(session)) -> API:
    return find(services(db), "id", api_id)


def operations(db):
    index = {api.id:api.model_dump(exclude={"id"}) for api in services(db)}
    return [Operation(**index[o.api_id], id=o.id, api_id=o.api_id, operation=o.operation,
                      **o.comparison) for o in db.scalars(select(ApiOperation).order_by(
                          ApiOperation.operation, ApiOperation.api_id))]


@router.get("/apis/{api_id}/operations")
def api_operations(api_id: UUID, db: Session = Depends(session)) -> list[Operation]:
    api_detail(api_id, db)
    return [r for r in operations(db) if r.api_id == api_id]


@router.get("/operations")
def inventory(protocol: Protocol | None = None, environment: Env | None = None,
              status: Literal["Matched","Documented only","Observed only"] | None = None,
              sort: Literal["name","operation","protocol"] = "name",
              offset: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=500),
              db: Session = Depends(session)) -> list[Operation]:
    rows = [r for r in operations(db) if (not protocol or r.protocol == protocol)
            and (not environment or r.environment == environment) and (not status or r.status == status)]
    return sorted(rows, key=lambda r:getattr(r, sort))[offset:offset+limit]


@router.get("/findings")
def findings(db: Session = Depends(session)) -> list[Operation]:
    return [r for r in operations(db) if r.issues]
