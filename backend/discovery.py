import json
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from attribution import decide, Decision
import pipeline
from db import session
from models import Asset, DiscoveryRun, Evidence
from observations import DEMO, APPROVED, approved, parse

router = APIRouter(prefix="/discovery", tags=["Synthetic discovery"])


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture: Literal["violet-v1"]


class Issue(BaseModel):
    line: int
    message: str


class Outcome(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    synthetic: bool
    status: Literal["running", "completed", "partial", "failed"]
    created_at: AwareDatetime
    finished_at: AwareDatetime | None
    processed: int
    new_assets: int
    new_evidence: int
    duplicates: int
    errors: list[Issue]
    evidence_ids: list[UUID]


def decisions(db):
    groups = defaultdict(list)
    for evidence in db.scalars(select(Evidence).where(
            Evidence.synthetic.is_(True), Evidence.evidence_type == "fixture-observation")):
        groups[evidence.asset_id].append(evidence)
    return {a.id: decide(groups[a.id], a.tracked) for a in db.scalars(
        select(Asset).where(Asset.synthetic.is_(True), Asset.id.in_(groups.keys())))}


def process(db, run, path=DEMO, reference=APPROVED):
    allowed = approved(reference)
    errors, links = [], set()
    if path.stat().st_size > 256_000:
        raise ValueError("Fixture too large")
    for index, line in enumerate(path.read_bytes().splitlines(), 1):
        run.processed += 1
        try:
            raw, stamp, subjects = parse(line)
        except ValidationError as exc:
            problem = exc.errors(include_input=False)[0]
            field = problem["loc"][0] if problem["loc"] else "record"
            safe = field if field in {"at", "name", "value", "rr", "subject", "sans",
                                      "asn", "registrant", "custodian", "service"} else "record"
            errors.append({"line": index, "message": f"{safe}: {problem['type']}"})
            continue
        except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
            errors.append({"line": index, "message": "Invalid source, fields, timestamp or reserved identity"})
            continue
        for name in subjects:
            asset = db.scalar(select(Asset).filter_by(hostname=name))
            if asset and not asset.synthetic:
                errors.append({"line": index, "message": "Non-synthetic identity collision"})
                continue
            if not asset:
                asset = Asset(hostname=name, environment="unknown", synthetic=True, tracked=name in allowed)
                db.add(asset)
                db.flush()
                run.new_assets += 1
            asset.tracked = name in allowed
            key = sha256(json.dumps([name, raw], sort_keys=True).encode()).hexdigest()
            provenance = path.name + ":" + key
            evidence = db.scalar(select(Evidence).filter_by(source=raw["source"], provenance=provenance))
            if evidence:
                run.duplicates += 1
            else:
                evidence = Evidence(asset_id=asset.id, synthetic=True, source=raw["source"],
                                    evidence_type="fixture-observation", observed_at=stamp,
                                    provenance=provenance, observation=raw)
                db.add(evidence)
                db.flush()
                run.new_evidence += 1
            links.add(str(evidence.id))
    run.errors = errors
    run.evidence_ids = sorted(links)
    run.status = ("partial" if errors else "completed") if links else "failed"


@router.post("/runs", response_model=Outcome)
def start(body: Request, db: Session = Depends(session)):
    pipeline.require_seed(db)
    run = DiscoveryRun(status="running", synthetic=True, created_at=datetime.now(timezone.utc))
    db.add(run)
    db.commit()
    try:
        db.execute(text("SELECT pg_advisory_xact_lock(70012026)"))
        process(db, run)
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()
        run.status = "failed"
        run.errors = [{"line": 0, "message": "Import rolled back. Check fixture and database."}]
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
    return run


@router.get("/runs", response_model=list[Outcome])
def history(db: Session = Depends(session)):
    return db.scalars(select(DiscoveryRun).order_by(DiscoveryRun.created_at.desc())).all()


@router.get("/runs/{run_id}", response_model=Outcome)
def detail(run_id: UUID, db: Session = Depends(session)):
    return db.get(DiscoveryRun, run_id) or missing()


def missing():
    raise HTTPException(404, "Discovery record not found")


@router.get("/assets/{asset_id}/attribution")
def explanation(asset_id: UUID, db: Session = Depends(session)) -> Decision:
    return decisions(db).get(asset_id) or missing()
