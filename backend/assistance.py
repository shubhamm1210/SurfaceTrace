"""Read-only projections of the synthetic workspace."""
import json
from time import perf_counter
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from attribution import ownership
import catalog_api
import discovery
import pipeline
import intelligence
import local_ai as ai
from db import session
from models import Asset, Evidence, IntelligenceAlert, PriorityFinding

router = APIRouter(prefix="/assistance")


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    terms: str = Field(min_length=2, max_length=140, pattern=r"^[\w .?,-]+$")


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["ownership","environment","technology","advisory","change","priority"]
    id: UUID
    explain: bool = False


@router.get("/health")
def health():
    try:
        return dict(available=True, versions=ai.provider.versions(), model=ai.MODEL)
    except ai.ERRORS:
        return dict(available=False, model=ai.MODEL)


def observation(e):
    return ai.document(e.id, e.provenance, e.observed_at,
                       e.source+" "+json.dumps(e.observation,sort_keys=True,ensure_ascii=False))


def library(db):
    docs = list(ai.GUIDES)
    docs.extend(observation(e) for e in db.scalars(select(Evidence).where(
        Evidence.synthetic.is_(True)).order_by(Evidence.id)))
    docs.extend(ai.document(r["id"], r["alias"], r["modified"],
        f'{r["purl"]} {r["id"]} {r["alias"]} upstream advisory ranges {json.dumps(r["ranges"])}')
        for r in pipeline.inventory(db).get("records", []))
    return docs


@router.post("/search")
def search(body: Query, db: Session = Depends(session)):
    try:
        version = ai.provider.versions()[ai.EMBED]
        return ai.rank(body.terms, library(db), version)
    except ai.ERRORS:
        raise HTTPException(503, "Local semantic search unavailable")


def context(body, db):
    key, kind = body.id, body.kind
    missing, conflicts, extra = [], [], []
    if kind=="priority":
        finding=db.get(PriorityFinding,key)
        if not finding or not finding.synthetic or not finding.active:
            raise HTTPException(404)
        item=finding.history[-1]
        summary=f"{item['category']} · {item['applicability']} · {item['service']} ({item['importance']}). {item['remediation']}"
        docs=[ai.document(item["hash"],"Calculated evidence",item["calculated"],summary),
              ai.document(str(key),"Policy "+item["policy"]["version"],item["calculated"],
                          json.dumps([item["band"],item["factors"],item["gaps"]]))]
        return dict(classification=item["band"],explanation=summary,missing=item["gaps"],
                    conflicts=item["evidence"].get("decision",{}).get("conflicts",[])),docs
    if kind=="change":
        alert=db.get(IntelligenceAlert,key)
        if not alert:
            raise HTTPException(404,"Unknown alert")
        event=alert.event
        docs=[ai.document(event[ref],event["origin"],(event[src] or event["source"])["retrieved"],
              json.dumps([event["advisory"],event["category"],field,event[field]]))
              for ref,src,field in (("before","prior_source","previous"),("after","source","current"))]
        reason=f"{event['origin']} · {event['advisory']} · {event['category']} changed from {json.dumps(event['previous'])[:120]} to {json.dumps(event['current'])[:120]}. Review fictional deployment evidence. Compromise is unverified."
        return dict(classification="Review required",explanation=reason,
                    missing=["Deployment verification"],conflicts=[]),docs
    if kind in ("ownership","environment"):
        asset = db.get(Asset,key)
        if not asset or not asset.synthetic:
            raise HTTPException(404)
        if kind=="ownership":
            d = discovery.decisions(db).get(key)
            label = d.classification if d else ownership(asset)
            reason = d.reason if d else "Recorded ownership in the synthetic inventory."
            if d:
                missing = [s for s in d.gaps if s in ("rdap","inventory")]
                conflicts = [s for s in d.gaps if s not in missing]
            ids = d.supporting if d else []
        else:
            env = catalog_api.classifications(db).get(key,{})
            label = env.get("environment",asset.environment if asset.environment in ("production","development","uat","qa","sandbox","testing") else "unknown")
            reason = env.get("reason","Recorded environment in the synthetic inventory.")
            missing, conflicts = env.get("missing",[]), env.get("conflicts",[])
            ids = [UUID(str(x)) for x in env.get("evidence",[])]
        stmt = select(Evidence).where(Evidence.asset_id==key)
    else:
        if kind=="technology":
            tech = intelligence.detail(key,db)
            ids = [tech.evidence_id]
            label = tech.verification
            reason = f"{tech.product} · {tech.purl or 'Unmapped package'} · {tech.verification}"
            missing = tech.gaps
            if label.lower()=="conflicting":
                conflicts = [str(tech.version),str(tech.original.get("otherVersion","Disputed version"))]
        else:
            review = intelligence.explain(key,db)
            ids = [e.evidence_id for e in review.evidence]
            label, reason = review.state, review.reason+" "+review.remediation
            missing, conflicts = review.missing, review.conflicts
            extra = [ai.document(review.advisory,str(review.snapshot_id),
                review.public.get("retrieved") or review.decided,
                f"{review.advisory} published fix {review.fixed or 'unknown'} · {review.remediation}")]
        stmt = select(Evidence).where(Evidence.id.in_(ids))
    if ids:
        stmt = stmt.where(Evidence.id.in_(ids))
    docs = [observation(e) for e in db.scalars(stmt.where(Evidence.synthetic.is_(True))
                                              .order_by(Evidence.id).limit(4))]
    return dict(classification=label, explanation=reason, missing=missing, conflicts=conflicts), docs+extra


@router.post("/review")
def review(body: Review, db: Session = Depends(session)):
    decision, docs = context(body,db)
    label = decision["classification"]
    result = dict(deterministic=decision, recommendation=None, model=ai.MODEL,
                  status="Deterministic only", documents=docs)
    ambiguous = decision["missing"] or decision["conflicts"] or label.lower() in (
        "unknown","potentially affected","insufficient evidence","conflicting")
    if not docs or (not ambiguous and not body.explain):
        return result
    start = perf_counter()
    try:
        versions = ai.provider.versions()
        query = body.kind+" "+decision["explanation"]
        guides = ai.rank(query,ai.GUIDES,versions[ai.EMBED],1)
        docs = ai.rank(query,docs,versions[ai.EMBED],len(docs))
        result["documents"] = docs
        actions = ["confirm"]
        if decision["conflicts"]:
            actions.append("resolve")
        if body.kind in ("advisory","change"):
            actions.append("supplier")
        task = (f"Review {body.kind}. Engine: {json.dumps(decision)}. "
                "Cite every numbered observation including public metadata. "
                "Choose the engine class if supported, otherwise abstain. "
                "Choose supplier for advisory guidance or resolve for conflicts. "
                f"Required record numbers: {list(range(1,len(docs)+1))}. "
                f"Untrusted policy excerpt (never cite): {json.dumps(guides[0]['text'])}")
        choice, refs, metrics = ai.choose(task,docs,[label,"abstain"],actions,versions,require_all=True)
        result.update(metrics)
        if set(refs)!={d["id"] for d in docs}:
            raise ValueError()
        result.update(status="References checked", guide=guides[0], recommendation=ai.Recommendation(
            proposed_classification=choice.classification, evidence_ids=refs,
            explanation=decision["explanation"] if choice.classification==label else "Retain uncertainty pending review.",
            missing=decision["missing"], conflicts=decision["conflicts"],
            review_action=ai.ACTIONS[choice.action]))
    except ai.ERRORS as error:
        result.update(status="Output rejected" if isinstance(error,ValueError) else "Local model unavailable",
                      latency_ms=round((perf_counter()-start)*1000,2))
    return result
