"""Read-only projections of the synthetic workspace."""
import json
from time import perf_counter
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session

from attribution import ownership
import catalog_api
import discovery
import pipeline
import retrieval
import intelligence
import local_ai as ai
from db import session
from public_advisories import digest
from models import Organisation, Asset, Evidence, IntelligenceAlert, PriorityFinding

router = APIRouter(prefix="/assistance")


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["semantic", "lexical", "auto"] = "semantic"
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


def workspace():
    # This is a single fixed fictional workspace, never selected by a request.
    return (Asset.synthetic, Asset.hostname.endswith(".violet.example"),
            or_(Asset.owner_id.is_(None), Asset.owner.has(
                and_(Organisation.synthetic, Organisation.name == "Synthetic Violet Bank"))))


def library(db):
    records = db.execute(select(Evidence, Asset.hostname).join(Asset).where(
        *workspace(), Evidence.synthetic).order_by(Evidence.id))
    docs = [dict(observation(e), asset=hostname) for e, hostname in records]
    docs.extend(ai.document(r["id"], r["alias"], r["modified"],
        f'{r["purl"]} {r["id"]} {r["alias"]} upstream advisory ranges {json.dumps(r["ranges"])}')
        for r in pipeline.inventory(db).get("records", []))
    return docs


@router.post("/search")
def search(body: Query, db: Session = Depends(session)):
    docs = library(db)
    if body.mode != "lexical":
        try:
            version = ai.provider.versions()[ai.EMBED]
            rows = retrieval.search(body.terms, docs, version)
            return [dict(d, method="MiniLM") for d in rows]
        except ai.ERRORS:
            if body.mode != "auto":
                raise HTTPException(503, "Local semantic search unavailable")
    return [dict(d, method="Lexical fallback" if body.mode == "auto" else "Lexical")
            for d in retrieval.search(body.terms, docs)]


def fact_lines(kind, docs):
    """Extract auditable statements. Imported text cannot supply new actions."""
    facts = []
    for d in docs:
        text = None
        if kind == "priority" and d["source"].startswith("Policy "):
            policy = json.loads(d["text"])
            points = [f"{k} {v:g}" if v is not None else f"{k} unknown"
                      for k, v in policy["points"].items()]
            if points:
                text = "Risk contributions in points · " + ", ".join(points) + "."
        elif kind in ("priority", "advisory") and d["source"] == "Dependency path" and len(d["id"]) == 64:
            path = json.loads(d["text"])
            status = "Evidence gaps remain" if path["gaps"] else "Recorded path"
            text = f'{status} for {path["service"]} · ' + " → ".join(path["path"]) + ". Deployment unverified."
        elif kind == "advisory" and d["id"].startswith("CVE-"):
            public = json.loads(d["text"])
            text = f'{d["id"]} · recorded fix {public["fix"] or "unknown"}. Verify the installed release.'
        if text:
            facts.append(dict(id=d["id"], text=text))
    return facts


def context(body, db):
    key, kind = body.id, body.kind
    missing, conflicts, extra = [], [], []
    if kind=="priority":
        finding=db.get(PriorityFinding,key)
        if not finding or not finding.synthetic or not finding.active:
            raise HTTPException(404)
        item=finding.history[-1]
        if not db.scalar(select(Asset.id).where(*workspace(), Asset.hostname == item["host"])):
            raise HTTPException(404)
        summary=f"{item['category']} · {item['applicability']} · {item['service']} ({item['importance']}). {item['remediation']}"
        docs=[ai.document(item["hash"],"Calculated evidence",item["calculated"],summary),
              ai.document(str(key),"Policy "+item["policy"]["version"],item["calculated"],
                          json.dumps(dict(score=item["score"], interval=item["interval"], gaps=item["gaps"],
                              points={f["name"]: f["points"] for f in item["factors"]})))]
        for path in item["paths"]:
            docs.append(ai.document(digest(path), "Dependency path", item["calculated"],
                json.dumps(dict(service=path["service"], path=path["path"], gaps=path["gaps"]))))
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
        reason=f"{event['origin']} · {event['advisory']} · {event['category']} changed. Compare the saved observations. Compromise is unverified."
        return dict(classification="Review required",explanation=reason,
                    missing=["Deployment verification"],conflicts=[]),docs
    if kind in ("ownership","environment"):
        asset = db.scalar(select(Asset).where(*workspace(), Asset.id==key))
        if not asset or not asset.synthetic:
            raise HTTPException(404)
        if kind=="ownership":
            d = discovery.decisions(db).get(key)
            label = d.classification if d else ownership(asset)
            reason = d.reason if d else "Recorded ownership in the synthetic inventory."
            if d:
                missing = [s for s in d.gaps if s in ("rdap","inventory")]
                conflicts = [s for s in d.gaps if s not in missing]
            if not d:
                missing = ["rdap", "inventory"]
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
                json.dumps(dict(advisory=review.advisory, osv=review.public.get("osv"), fix=review.fixed)))]
        stmt = select(Evidence).where(Evidence.id.in_(ids))
    if ids:
        stmt = stmt.where(Evidence.id.in_(ids))
    records = list(db.scalars(stmt.join(Asset).where(*workspace(), Evidence.synthetic)
                              .order_by(Evidence.id)))
    if ids and set(ids) != {r.id for r in records}:
        raise HTTPException(404, "Record outside the fictional workspace")
    docs = [observation(e) for e in records]
    if kind == "advisory":
        component_ids = {tech.original.get("id") for tech in review.evidence}
        for p in pipeline.supply(db).get("impacts", []):
            if p["component"] in component_ids and p["advisory"] == review.advisory:
                extra.append(ai.document(digest(p), "Dependency path", review.decided,
                    json.dumps(dict(service=p["service"], path=p["path"], gaps=p["gaps"]))))
    return dict(classification=label, explanation=reason, missing=missing, conflicts=conflicts), docs+extra


def summarize_priority(docs, facts, versions, trace):
    """Let the model select the focus. Render only source-backed values and paths."""
    policy = next(d for d in docs if d["source"].startswith("Policy "))
    points = json.loads(policy["text"])["points"]
    candidates = []
    for key, value in points.items():
        statement = (f"{key} is unverified." if value is None
                     else f"{key} contributes {value:g} points to this assessment.")
        candidates.append((key, policy["id"], statement))
    for i, fact in enumerate(facts):
        if fact["id"] != policy["id"]:
            candidates.append((f"path{i}", fact["id"], fact["text"]))
    if not candidates:
        return None, {}
    packet = [ai.document(key, ref, policy["observed"], f"{key} · {statement}")
              for key, ref, statement in candidates]
    # This task selects a defensible emphasis, not a replacement risk score.
    task = ("Choose the most useful fact for an analyst to review. "
            "Return its exact key as classification and cite its record number. "
            "Choose resolve for uncertainty or confirm for a recorded fact.")
    choice, refs, metrics = ai.choose(task, packet, [c[0] for c in candidates]+["abstain"],
                                     ["confirm", "resolve"], versions, trace=trace, single_source=True)
    if choice.classification == "abstain":
        return None, metrics
    if choice.classification not in refs:
        raise ValueError("Selected fact missing from citations")
    selected = {key:(ref, statement) for key, ref, statement in candidates}
    source, statement = selected[choice.classification]
    return dict(text=statement, evidence_id=source, action=ai.ACTIONS[choice.action]), metrics


@router.post("/review")
def review(body: Review, db: Session = Depends(session)):
    decision, docs = context(body,db)
    label = decision["classification"]
    result = dict(facts=fact_lines(body.kind, docs), deterministic=decision, recommendation=None, model=ai.MODEL,
                  status="Deterministic only", documents=docs)
    ambiguous = decision["missing"] or decision["conflicts"] or label.lower() in (
        "unknown","potentially affected","insufficient evidence","conflicting")
    result["review_required"] = bool(ambiguous or not docs)
    if not docs or (not ambiguous and not body.explain):
        return result
    start = perf_counter()
    trace = {}
    try:
        versions = ai.provider.versions()
        if body.kind == "priority":
            summary, metrics = summarize_priority(docs, result["facts"], versions, trace)
            result.update(metrics, summary=summary, review_required=True,
                          status="References checked" if summary else "Model abstained")
            return result
        # Keep model guidance outside the numbered evidence.
        actions = ["confirm", "resolve"]
        if body.kind in ("advisory", "change", "priority"):
            actions.append("supplier")
        docs = list(retrieval.unique(docs))
        docs = ai.rank(ai.RULES[body.kind], docs, versions[ai.EMBED], len(docs))
        result["documents"] = docs
        # Dependency paths document impact. They do not decide version applicability.
        if body.kind == "advisory":
            docs = [d for d in docs if d["source"] != "Dependency path"]
        task = ai.task(body.kind) + " Cite all supplied records once, most important first."
        choice, refs, metrics = ai.choose(task, docs,
            ai.CLASSES[body.kind] + ["abstain"], actions, versions, require_all=True, trace=trace)
        result.update(metrics)
        if choice.classification == "abstain":
            result.update(status="Model abstained", review_required=True)
            return result
        # Review packets are small and prefiltered by the record being examined.
        # Do not accept an interpretation that omits a contrary declaration.
        if set(refs) != {d["id"] for d in docs}:
            raise ValueError("Incomplete support")
        disagreement = choice.classification != label
        explanation = ("The proposal differs from the saved assessment. Resolve the discrepancy."
                       if disagreement else "The proposal agrees with the saved assessment.")
        # The model chooses emphasis and ordering. Only render factual text from source fields.
        selected = {f["id"]: f["text"] for f in result["facts"]}
        result["focus"] = next((key for key in refs if key in selected), None)
        result.update(status="References checked", disagreement=disagreement,
            review_required=bool(ambiguous or disagreement or choice.action != "confirm"),
            recommendation=ai.Recommendation(
                proposed_classification=choice.classification, evidence_ids=refs,
                explanation=explanation, missing=decision["missing"], conflicts=decision["conflicts"],
                review_action=ai.ACTIONS[choice.action]))
    except ai.ERRORS as error:
        if "latency_ms" in trace:
            result.update(latency_ms=trace["latency_ms"], cached=trace["cached"])
        status = "Output rejected" if isinstance(error, ValueError) else "Local model unavailable"
        if str(error) == "Incomplete context":
            status = "Evidence exceeds context budget"
        result.update(status=status,
                      review_required=True, elapsed_ms=round((perf_counter()-start)*1000,2))
    return result
