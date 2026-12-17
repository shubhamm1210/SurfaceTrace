from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, field_validator
from sqlalchemy import select, text, func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from db import config, session
from models import Asset, AuthorisedScope, Evidence, Organisation
from seed import fixtures, ingest
from discovery import router, decisions
from attribution import Decision, Classification, ownership
import catalog_api
import intelligence
import assistance
import supply_api
import threats
import priorities
import monitoring
import relationships

app = FastAPI(title="SurfaceTrace", version="0.8.0",lifespan=monitoring.lifespan)
app.include_router(monitoring.router)
app.include_router(relationships.router)
app.include_router(intelligence.router)
app.include_router(assistance.router)
app.include_router(supply_api.router)
app.include_router(threats.router)
app.include_router(priorities.router)
app.include_router(catalog_api.router)
app.include_router(router)
app.add_middleware(CORSMiddleware, allow_origins=[
    str(origin) for origin in config.frontend_origins if origin != "*"
], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.exception_handler(SQLAlchemyError)
async def unavailable(request, exc):
    return JSONResponse({"detail": "Database unavailable"}, status_code=503)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/db", responses={503: {"description": "Database unavailable"}})
def database(db: Session = Depends(session)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "connected"}


class AssetView(BaseModel):
    environment_result: catalog_api.Decision | None = None
    attribution: Decision | None = None
    id: UUID
    hostname: str
    owner_id: UUID | None
    owner: str | None
    environment: str
    lifecycle: str
    ownership: str
    tracked: bool
    synthetic: bool


@app.get("/assets")
def inventory(attribution: Classification | None = None, tracked: bool | None = None,
              discovered: bool | None = None, shadow: bool | None = None,
              db: Session = Depends(session)) -> list[AssetView]:
    results = decisions(db)
    environments = catalog_api.classifications(db)
    rows = db.scalars(select(Asset).options(joinedload(Asset.owner)).order_by(Asset.hostname))
    return [AssetView(id=a.id, hostname=a.hostname, owner_id=a.owner_id,
                      owner=a.owner.name if a.owner else None,
                      environment_result=environments.get(a.id),
                      environment=environments[a.id]["environment"] if a.id in environments else
                      a.environment if a.environment in {"production","development","uat","qa","sandbox","testing"} else "unknown",
                      attribution=results.get(a.id),
                      ownership=results[a.id].classification if a.id in results else ownership(a),
                      lifecycle="legacy" if a.environment == "legacy" else "unknown",
                      tracked=a.tracked, synthetic=a.synthetic) for a in rows
            if (tracked is None or tracked == a.tracked)
            and (discovered is None or discovered == (a.id in results))
            and (shadow is None or shadow == bool(a.id in results and results[a.id].shadow))
            and (attribution is None or (a.id in results and results[a.id].classification == attribution))]


class ImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    asset_id: UUID
    synthetic: Literal[True]
    fixture: Literal["bank-v1"]

    @field_validator("synthetic", mode="before")
    @classmethod
    def require_true(cls, value):
        if value is not True:
            raise ValueError("Expected JSON true")
        return value


class EvidenceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    asset_id: UUID
    evidence_type: str
    observed_at: AwareDatetime
    created_at: AwareDatetime
    source: str
    provenance: str
    observation: dict
    synthetic: bool


@app.post("/evidence")
def import_fixture(body: ImportRequest, db: Session = Depends(session)) -> EvidenceView:
    asset = db.get(Asset, body.asset_id)
    if not asset:
        raise HTTPException(404, "Unknown asset")
    if not asset.synthetic or asset.hostname not in fixtures:
        raise HTTPException(403, "Asset outside synthetic catalogue")
    result = EvidenceView.model_validate(ingest(db, asset))
    db.commit()
    return result


@app.get("/evidence", response_model=list[EvidenceView])
def evidence(asset_id: UUID | None = None, limit: int = Query(100, ge=1, le=500),
             offset: int = Query(0, ge=0), db: Session = Depends(session)):
    stmt = select(Evidence)
    if asset_id is not None:
        stmt = stmt.where(Evidence.asset_id == asset_id)
    return db.scalars(stmt.order_by(Evidence.created_at, Evidence.id).limit(limit).offset(offset)).all()


def in_scope(db, organisation_id, asset_id):
    return db.scalar(select(AuthorisedScope.id).filter_by(
        organisation_id=organisation_id, asset_id=asset_id, synthetic=True, revoked=False
    ).where(AuthorisedScope.starts_at <= func.now(), AuthorisedScope.expires_at > func.now(),
            AuthorisedScope.asset_id == Asset.id, Asset.synthetic.is_(True),
            AuthorisedScope.organisation_id == Organisation.id,
            Organisation.synthetic.is_(True))) is not None


@app.get("/scope/check")
def check(organisation_id: UUID, asset_id: UUID, db: Session = Depends(session)) -> dict[str, bool]:
    return {"in_scope": in_scope(db, organisation_id, asset_id), "active_allowed": False}
