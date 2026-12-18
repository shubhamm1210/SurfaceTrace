"""Database-backed offline teaching review. HTTP requests never initiate sync."""
from collections import defaultdict
from hashlib import sha256
from datetime import datetime, timezone, timedelta
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, AwareDatetime
from sqlalchemy import select, text
from sqlalchemy.orm import Session

import pipeline
from db import session
from models import (Asset, Product, Technology, Evidence, Advisory, AdvisorySnapshot,
                    IntelligenceRun, Finding, Applicability)
from observations import ROOT
from public_advisories import CVE, ALIAS, URLS, read_cache, digest, LIVE
from software_review import parse_row, review, assigned
from component_lab import PIN, catalogue, exercise

router = APIRouter(prefix="/intelligence", tags=["Synthetic software review"])
FIXTURE = ROOT / "datasets/synthetic/technology.jsonl"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture: Literal["software-lab-v1","components-v1"]


class Run(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: AwareDatetime
    snapshot_id: UUID
    technology_ids: list[UUID]
    decision_ids: list[UUID]
    errors: list[str]


class Tech(BaseModel):
    relationships: list[str] = []
    id: UUID
    asset_id: UUID
    host: str
    synthetic: Literal[True]
    product: str
    vendor: str | None
    category: str
    purl: str | None
    version: str | None
    verification: str
    confidence: str
    distribution: str | None
    gaps: list[str]
    source: str
    evidence_id: UUID
    observed: AwareDatetime
    provenance: str
    original: dict


State = Literal["Affected","Unaffected","Potentially affected","Insufficient evidence"]


class Decision(BaseModel):
    id: UUID
    advisory: str
    aliases: list[str]
    state: State
    matched: list[str]
    missing: list[str]
    conflicts: list[str]
    reason: str
    method: str
    remediation: str
    fixed: str | None
    decided: AwareDatetime
    evidence: list[Tech]
    public: dict
    snapshot_id: UUID


def ensure(db, model, lookup, **data):
    obj = db.scalar(select(model).filter_by(**lookup))
    if not obj:
        obj = model(**lookup, **data)
        db.add(obj)
        db.flush()
    return obj


def cache():
    try:
        return read_cache(LIVE) if LIVE.exists() else read_cache()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(503, "Public snapshot unavailable or invalid")


def import_lab(db, bundle):
    sources = bundle["sources"]
    snapshot = ensure(db, AdvisorySnapshot, dict(digest=digest(sources)),
                      synthetic=False, sources=sources)
    aliases = [ALIAS] if CVE in sources.get("osv",{}).get("data",{}).get("aliases",[]) else []
    advisory = ensure(db, Advisory, dict(identifier=CVE), synthetic=False, aliases=aliases)
    advisory.aliases = aliases
    groups = defaultdict(list)
    tech_ids, decisions, errors = [], [], []
    if FIXTURE.stat().st_size > 64000:
        raise HTTPException(422, "Invalid teaching catalogue")
    content = FIXTURE.read_bytes().replace(b"\r\n", b"\n")
    if sha256(content).hexdigest() != "b4acd3e3cb7c37367cdbb33e6c64e61814ca22fe37e34c01ce0a14647b446c03":
        raise HTTPException(422, "Expected the reviewed software-lab-v1 fixture")
    for i, line in enumerate(content.splitlines(),1):
        try:
            row, info = parse_row(line)
            asset = db.scalar(select(Asset).filter_by(hostname=row.host, synthetic=True))
            if asset is None:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            errors.append(f"Line {i}: missing synthetic asset or invalid observation")
            continue
        raw = json.loads(line)
        evidence = ensure(db, Evidence, dict(source="lab-"+row.source,
            provenance=FIXTURE.name+":"+digest(raw)), synthetic=True, asset_id=asset.id,
            observation=raw, observed_at=row.at, evidence_type="software-declaration")
        product = None
        if info["key"]:
            product = ensure(db, Product, dict(canonical=info["key"]), synthetic=True,
                identity_data={k:info[k] for k in ("product","vendor","category","purl")})
        tech = ensure(db, Technology, dict(evidence_id=evidence.id), synthetic=True,
                      product_id=product.id if product else None, metadata_record=info)
        if str(tech.id) in tech_ids:
            continue
        tech_ids.append(str(tech.id))
        if assigned(row, info, sources):
            groups[asset.id, info["key"]].append((row, info, tech))
    for group in groups.values():
        tech = group[0][2]
        rationale = review([(r,t) for r,t,_ in group], sources)
        rationale["ids"] = sorted(str(t.id) for _,_,t in group)
        key = digest([CVE, snapshot.digest, rationale])
        decision = db.scalar(select(Applicability).filter_by(digest=key))
        if not decision:
            finding = ensure(db, Finding, dict(evidence_id=tech.evidence_id,
                summary="Synthetic review · "+CVE+" · "+rationale["state"]), synthetic=True, verified=False)
            decision = ensure(db, Applicability, dict(digest=key), synthetic=True,
                technology_id=tech.id, advisory_id=advisory.id, snapshot_id=snapshot.id,
                finding_id=finding.id, rationale=rationale)
        decisions.append(str(decision.id))
    run = IntelligenceRun(synthetic=True, snapshot_id=snapshot.id, technology_ids=tech_ids,
                          decision_ids=decisions, errors=errors)
    db.add(run)
    db.flush()
    return run


def import_components(db):
    bundle = catalogue()
    components, results = exercise("demo")
    snapshot = ensure(db, AdvisorySnapshot, dict(digest=PIN), synthetic=False, sources=bundle)
    entries = {}
    for record in bundle["records"]:
        advisory = ensure(db, Advisory, dict(identifier=record["id"]),
                          synthetic=False, aliases=[record["alias"]])
        entries[record["id"]] = advisory
    ids, decisions, errors = [], [], []
    for key,(row,info) in components.items():
        asset = db.scalar(select(Asset).filter_by(hostname=row["host"], synthetic=True))
        if asset is None:
            errors.append(f"{key}: seed the original fictional assets first")
            continue
        evidence = ensure(db, Evidence, dict(source="lab-"+row["source"],
            provenance="components.jsonl:"+digest(row)), synthetic=True, asset_id=asset.id,
            observation=row, observed_at=datetime.fromisoformat(row["observed"]), evidence_type="component")
        product = None
        if info["purl"]:
            product = db.scalar(select(Product).where(Product.identity_data["purl"].astext==info["purl"]))
            if not product:
                product = ensure(db, Product, dict(canonical=info["purl"]), synthetic=True,
                    identity_data={k:info[k] for k in ("product","category","purl")})
        tech = ensure(db, Technology, dict(evidence_id=evidence.id), synthetic=True,
                      product_id=product.id if product else None, metadata_record=info)
        ids.append(str(tech.id))
        for (component,identifier),reason in results.items():
            if component != key:
                continue
            rationale = dict(reason,ids=[str(tech.id)])
            finding = ensure(db, Finding, dict(evidence_id=evidence.id,
                summary=f"Fictional package review · {identifier} · {reason['state']}"),
                synthetic=True, verified=False)
            decision = ensure(db, Applicability, dict(digest=digest([identifier,PIN,rationale])),
                synthetic=True, technology_id=tech.id, advisory_id=entries[identifier].id,
                finding_id=finding.id, snapshot_id=snapshot.id, rationale=rationale)
            decisions.append(str(decision.id))
    run = IntelligenceRun(synthetic=True, snapshot_id=snapshot.id, technology_ids=ids,
                          decision_ids=decisions, errors=errors)
    db.add(run)
    db.flush()
    return run


@router.post("/runs", response_model=Run)
def start(body: Input, db: Session = Depends(session)):
    db.execute(text("SELECT pg_advisory_xact_lock(70012026)"))
    pipeline.require_seed(db)
    run = import_components(db) if body.fixture=="components-v1" else import_lab(db, cache())
    pipeline.require(not run.errors, "Resolve missing fictional assets or invalid software records.")
    db.commit()
    return run


@router.get("/runs", response_model=list[Run])
def history(db: Session = Depends(session)):
    return db.scalars(select(IntelligenceRun).order_by(IntelligenceRun.created_at.desc())).all()


def latest(db):
    return db.scalar(select(IntelligenceRun).order_by(IntelligenceRun.created_at.desc()).limit(1))


def technologies(db, ids):
    links = defaultdict(set)
    for tech_id, cve in db.execute(select(Applicability.technology_id, Advisory.identifier)
            .join(Advisory, Advisory.id==Applicability.advisory_id)
            .where(Applicability.technology_id.in_([UUID(i) for i in ids]))):
        links[tech_id].add(cve)
    stmt = (select(Technology, Evidence, Asset).join(Evidence, Technology.evidence_id==Evidence.id)
            .join(Asset, Evidence.asset_id==Asset.id).where(Technology.id.in_([UUID(i) for i in ids]))
            .order_by(Asset.hostname, Evidence.source))
    return [Tech(id=t.id, asset_id=a.id, host=a.hostname, synthetic=e.synthetic,
                 **t.metadata_record, source=e.source, evidence_id=e.id, observed=e.observed_at,
                 relationships=sorted(links[t.id]), provenance=e.provenance,
                 original=e.observation) for t,e,a in db.execute(stmt)]


@router.get("/technologies")
def inventory(product: str | None = Query(None,max_length=60), offset: int = Query(0,ge=0),
              limit: int = Query(100,ge=1,le=500), db: Session = Depends(session)) -> list[Tech]:
    run = latest(db)
    rows = technologies(db,run.technology_ids) if run else []
    return [t for t in rows if not product or t.product == product][offset:offset+limit]


@router.get("/technologies/{tech_id}")
def detail(tech_id: UUID, db: Session = Depends(session)) -> Tech:
    rows = technologies(db,[str(tech_id)])
    if not rows:
        raise HTTPException(404,"Unknown technology")
    return rows[0]


def decision_view(db, item, indexed=None, snapshot=None):
    snapshot = snapshot or db.get(AdvisorySnapshot,item.snapshot_id)
    sources = snapshot.sources
    if snapshot.digest==PIN:
        identifier = db.get(Advisory,item.advisory_id).identifier
        record = next(r for r in sources["records"] if r["id"]==identifier)
        return Decision(id=item.id,advisory=identifier,aliases=[record["alias"]],
            decided=item.created_at,snapshot_id=item.snapshot_id,**item.rationale,
            evidence=[indexed[item.technology_id]] if indexed else technologies(db,item.rationale["ids"]),
            public={**{k:record.get(k) for k in ("nvd","epss","kev")},
                    "osv":{"modified":record["modified"],"ranges":record["ranges"]},
                    "retrieved":sources["sources"][record["source"]]["retrieved"]})
    return Decision(id=item.id, advisory=CVE, aliases=[ALIAS] if "osv" in sources else [],
        decided=item.created_at, snapshot_id=item.snapshot_id, **item.rationale,
        evidence=technologies(db,item.rationale["ids"]),
        public={key:v["data"] for key,v in sources.items()})


@router.get("/vulnerabilities")
def reviews(state: State | None = None, offset: int = Query(0,ge=0), limit: int = Query(100,ge=1,le=500),
            run_id: UUID | None = None, db: Session = Depends(session)) -> list[Decision]:
    run = db.get(IntelligenceRun,run_id) if run_id else latest(db)
    if not run:
        return []
    items = db.scalars(select(Applicability).where(
        Applicability.id.in_([UUID(i) for i in run.decision_ids])).order_by(Applicability.id))
    snapshot = db.get(AdvisorySnapshot,run.snapshot_id)
    indexed = {t.id:t for t in technologies(db,run.technology_ids)} if snapshot.digest==PIN else None
    page = [d for d in items if not state or d.rationale["state"]==state][offset:offset+limit]
    return [decision_view(db,d,indexed,snapshot) for d in page]


@router.get("/vulnerabilities/{decision_id}")
def explain(decision_id: UUID, db: Session = Depends(session)) -> Decision:
    item = db.get(Applicability,decision_id)
    if not item:
        raise HTTPException(404,"Unknown decision")
    return decision_view(db,item)


@router.get("/advisories/{identifier}")
def advisory_detail(identifier: str) -> dict:
    for row in catalogue()["records"]:
        if identifier in (row["id"],row["alias"]):
            return dict(identifier=row["id"],record=row,snapshot=PIN)
    sources = cache()["sources"]
    if identifier != CVE and not (identifier == ALIAS and "osv" in sources):
        raise HTTPException(404,"Unknown advisory")
    return dict(identifier=CVE, sources=sources)


@router.get("/catalogue")
def catalogue_metadata() -> dict:
    return dict(**catalogue(),checksum=PIN)


@router.get("/status")
def status() -> dict:
    data = cache()
    result = {}
    for key in URLS:
        entry = data["sources"].get(key)
        stamp = entry["retrieved"] if entry else None
        stale = datetime.now(timezone.utc)-datetime.fromisoformat(stamp)>timedelta(days=7) if stamp else None
        result[key] = dict(retrieved=stamp, stale=stale, available=bool(entry),
                           error=data["errors"].get(key))
    return dict(attempted=data["attempted"], providers=result)
