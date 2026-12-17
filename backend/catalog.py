"""Offline catalogue projections. Only called with the bundled catalogue or test data."""
from collections import defaultdict
from hashlib import sha256
import json
import re
from datetime import timezone

from graphql import GraphQLError
from sqlalchemy import select
from xml.etree.ElementTree import ParseError

from catalog_formats import decode
from models import Asset, Website, ServiceAPI, ApiOperation, Evidence, EnvironmentResult, InventoryRun
from observations import ROOT

DEMO = ROOT / "datasets/synthetic/catalog.jsonl"
TOKENS = {"prod":"production", "production":"production", "uat":"uat", "qa":"qa",
          "dev":"development", "development":"development", "test":"testing",
          "testing":"testing", "sandbox":"sandbox"}


def hints(text):
    return {TOKENS[w] for w in re.split("[^a-z0-9]+", (text or "").lower()) if w in TOKENS}


def classify(host, records):
    strong, service, descriptions = set(), set(), set()
    refs = []
    for record in records:
        row = record.observation
        if row.get("environment") in TOKENS:
            strong.add(TOKENS[row["environment"]])
        if row.get("tier") in TOKENS:
            service.add(TOKENS[row["tier"]])
        descriptions.update(hints(row.get("description")))
        refs.append(str(record.id))
    naming = hints(host)
    weak = service | descriptions | naming
    conflicts = []
    missing = []
    result, confidence = "unknown", "insufficient"
    if not strong:
        missing.append("No explicit environment declaration")
    if len(strong | service) > 1 or (not strong and len(weak) > 1):
        conflicts = sorted(strong | weak)
        reason = "Contradictory declarations or service signals require review."
        confidence = "conflicting"
    elif strong:
        result = next(iter(strong))
        confidence = "declared"
        conflicts = sorted(weak - strong)
        reason = "Explicit declaration takes precedence over descriptive or naming hints."
    elif len(weak) == 1 and sum(bool(x) for x in [service, descriptions, naming]) >= 2:
        result = next(iter(weak))
        confidence = "corroborated"
        reason = "Two independent signal types agree."
    else:
        missing.append("Insufficient corroboration")
        reason = "No reliable environment declaration or matching pair of signals."
    return dict(environment=result, confidence=confidence, reason=reason, conflicts=conflicts,
                missing=missing, evidence=sorted(refs), signals={
                    "declarations":sorted(strong), "service":sorted(service),
                    "description":sorted(descriptions), "hostname":sorted(naming)})


def compare(entries):
    docs = [e for e in entries if e["source"] != "gateway"]
    seen = [e for e in entries if e["source"] == "gateway"]
    issues = []
    status = "Matched" if docs and seen else "Documented only" if docs else "Observed only"
    if not docs:
        issues.append("Potentially undocumented")
    if not seen:
        issues.append("Not observed")
    for key, issue in [("version","Version mismatch"), ("auth","Authentication mismatch")]:
        left, right = ({e[key] for e in group if e[key] is not None} for group in (docs, seen))
        if key == "auth":
            # A gateway can report just one of several permitted alternatives.
            permitted = {choice for declaration in left for choice in declaration.split(" or ")}
            mismatch = not right.issubset(permitted)
        else:
            mismatch = left != right
        if left and right and mismatch:
            issues.append(issue)
    auth = sorted({e["auth"] for e in docs if e["auth"] is not None})
    return dict(status=status, issues=issues, authentication=" / ".join(auth) or "Not documented",
                runtime="Unknown", observations=entries)


def save(db, model, keys, **fields):
    obj = db.scalar(select(model).filter_by(**keys))
    if obj is None:
        obj = model(synthetic=True, **keys)
        db.add(obj)
    if not obj.synthetic:
        raise ValueError("Synthetic catalogue collision")
    for key, value in fields.items():
        setattr(obj, key, value)
    db.flush()
    return obj


def process_catalog(db, path=DEMO):
    sources = (path, path.with_suffix(".gateway.jsonl"))
    if any(p.stat().st_size > 300000 for p in sources):
        raise ValueError("Oversized fixture")
    errors, added, duplicates = [], 0, 0
    assets = {a.hostname:a for a in db.scalars(select(Asset).where(Asset.synthetic.is_(True)))}
    lines = [(p, n, line) for p in sources
             for n, line in enumerate(p.read_bytes().splitlines(), 1)]
    for origin, n, line in lines:
        try:
            item, raw, _, _ = decode(line)
            if (origin == sources[1]) != (item.source == "gateway"):
                raise ValueError
            asset = assets[item.host]
        except (ValueError, TypeError, KeyError, AttributeError, ParseError, GraphQLError,
                RecursionError, OverflowError, LookupError):
            errors.append(f"{origin.name} line {n}: invalid record or missing synthetic asset")
            continue
        digest = sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
        provenance = origin.name + ":" + digest
        if db.scalar(select(Evidence.id).filter_by(source=item.source, provenance=provenance)):
            duplicates += 1
            continue
        db.add(Evidence(asset_id=asset.id, synthetic=True, source=item.source,
                        evidence_type="catalog", observation=raw, provenance=provenance,
                        observed_at=item.at.astimezone(timezone.utc)))
        added += 1
    rebuild(db, assets)
    status = ("partial" if errors else "completed") if added + duplicates else "failed"
    run = InventoryRun(synthetic=True, processed=len(lines), added=added,
                       duplicates=duplicates, errors=errors, status=status)
    db.add(run)
    db.flush()
    return run


def rebuild(db, assets):
    sites, env, ops = defaultdict(list), defaultdict(list), defaultdict(list)
    records = db.scalars(select(Evidence).where(
        Evidence.synthetic.is_(True), Evidence.evidence_type.in_(["catalog","inventory"])
    ).order_by(Evidence.observed_at, Evidence.provenance))
    for e in records:
        if e.evidence_type == "inventory":
            env[e.asset_id].append(e)
            continue
        item, _, protocol, operations = decode(json.dumps(e.observation))
        if protocol is None:
            env[e.asset_id].append(e)
            if item.source == "website":
                sites[e.asset_id, item.name].append(e)
            continue
        for operation, auth, scope in operations:
            ops[e.asset_id, item.name, protocol, item.base, operation].append(dict(
                source=e.source, version=item.version, auth=auth, scope=scope,
                at=e.observed_at.isoformat(), evidence=str(e.id), provenance=e.provenance))
    for asset in assets.values():
        save(db, EnvironmentResult, dict(asset_id=asset.id),
             decision=classify(asset.hostname, env[asset.id]))
    for (aid, name), group in sites.items():
        last = group[-1].observation
        save(db, Website, dict(asset_id=aid, name=name), details=dict(
            service=last["service"], exposure=last.get("exposure","unknown"),
            documented=last.get("documented"), source=group[-1].source,
            first_seen=group[0].observed_at.isoformat(), last_seen=group[-1].observed_at.isoformat(),
            evidence=[str(e.id) for e in group]))
    for (aid, name, protocol, base, operation), entries in ops.items():
        api = save(db, ServiceAPI, dict(asset_id=aid, name=name, protocol=protocol, base_path=base))
        save(db, ApiOperation, dict(api_id=api.id, operation=operation), comparison=compare(entries))
