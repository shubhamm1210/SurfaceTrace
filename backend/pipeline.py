"""Read the sealed workspace from persisted evidence, never from replay inputs."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from component_lab import PIN
from models import (Advisory, AdvisorySnapshot, Applicability, Asset, Dependency,
                    DiscoveryRun, Evidence, IntelligenceRun, InventoryRun, SupplyRun, Technology, Website,
                    ApiOperation)
from public_advisories import digest


def require(condition, instruction):
    if not condition:
        raise HTTPException(409, instruction)


def require_seed(db):
    # Discovery can create assets independently. Identity alone is insufficient.
    from seed import fixtures
    hosts = set(db.scalars(select(Asset.hostname).join(Evidence).where(
        Asset.synthetic, Evidence.synthetic, Evidence.source == "phase0",
        Evidence.evidence_type == "inventory")))
    require(fixtures.keys() <= hosts, "Initialize the fictional workspace with python seed.py first.")


def inventory(db):
    run = db.scalar(select(IntelligenceRun).join(AdvisorySnapshot).where(
        IntelligenceRun.synthetic, AdvisorySnapshot.digest == PIN
    ).order_by(IntelligenceRun.created_at.desc(), IntelligenceRun.id.desc()).limit(1))
    if not run or run.errors:
        return {}
    rows = db.execute(select(Technology, Evidence, Asset)
        .join(Evidence, Technology.evidence_id == Evidence.id)
        .join(Asset, Asset.id == Evidence.asset_id)
        .where(Technology.synthetic, Asset.synthetic, Evidence.synthetic,
               Evidence.evidence_type == "component",
               Technology.id.in_(list(map(UUID, run.technology_ids)))))
    products, keys, decisions = {}, {}, {}
    for tech, evidence, asset in rows:
        row = evidence.observation
        if row["host"] != asset.hostname or row["id"] in products:
            return {}
        keys[tech.id] = row["id"]
        products[row["id"]] = (row, dict(tech.metadata_record, evidence_id=str(evidence.id),
            technology_id=str(tech.id), provenance=evidence.provenance))
    if len(products) != len(run.technology_ids) or not products:
        return {}
    for decision, identifier in db.execute(select(Applicability, Advisory.identifier)
            .join(Advisory).where(Applicability.synthetic, Applicability.snapshot_id == run.snapshot_id,
                                  Applicability.id.in_(list(map(UUID, run.decision_ids))))):
        if decision.technology_id not in keys:
            return {}
        decisions[keys[decision.technology_id], identifier] = dict(
            decision.rationale, decision_id=str(decision.id))
    if not decisions or len(decisions) != len(run.decision_ids):
        return {}
    return dict(products=dict(sorted(products.items())), decisions=dict(sorted(decisions.items())),
                records=db.get(AdvisorySnapshot, run.snapshot_id).sources["records"])


def supply(db):
    snapshot = db.scalar(select(SupplyRun.snapshot).filter_by(synthetic=True)
                         .order_by(SupplyRun.created_at.desc(), SupplyRun.id.desc()).limit(1))
    if not snapshot or "inventory_hash" not in snapshot or "register" not in snapshot:
        return {}
    assets = {n["id"]: n["asset_id"] for n in snapshot["nodes"] if n["kind"] == "Asset"}
    for edge in snapshot["edges"]:
        if "dependency_id" in edge:
            link = db.get(Dependency, UUID(edge["dependency_id"]))
            if (not link or not link.synthetic
                    or str(link.consumer_id) != assets.get(edge["source"])
                    or str(link.provider_id) != assets.get(edge["target"])):
                return {}
    if snapshot["inventory_hash"] != digest(inventory(db).get("products", {})):
        return {}
    return snapshot


def require_supply(db):
    graph = supply(db)
    require(graph, "Process component inventory and then the fictional supply chain first.")
    return graph


def usable_discovery(run):
    # The sealed demonstration deliberately contains one malformed observation.
    return bool(run.evidence_ids) and (run.status == "completed" or (
        run.status == "partial" and run.errors == [{"line": 23, "message": "value: missing"}]))


def missing(db, graph, feed):
    steps = []
    if not db.scalar(select(Evidence.id).filter_by(synthetic=True, source="phase0").limit(1)):
        steps.append("seed the fictional workspace")
    discovery = db.scalar(select(DiscoveryRun).filter_by(synthetic=True)
                          .order_by(DiscoveryRun.created_at.desc()).limit(1))
    if not discovery or not usable_discovery(discovery):
        steps.append("run discovery")
    elif set(discovery.evidence_ids) - {str(key) for key in db.scalars(
            select(Evidence.id).filter_by(synthetic=True, evidence_type="fixture-observation"))}:
        steps.append("run discovery")
    catalog = db.scalar(select(InventoryRun).filter_by(synthetic=True)
                        .order_by(InventoryRun.created_at.desc()).limit(1))
    if (not catalog or catalog.status != "completed"
            or not db.scalar(select(Website.id).filter_by(synthetic=True).limit(1))
            or not db.scalar(select(ApiOperation.id).filter_by(synthetic=True).limit(1))):
        steps.append("process service inventory")
    if not graph.get("nodes"):
        steps.append("process component inventory and supply chain")
    if not feed["records"]:
        steps.append("load the public advisory cache")
    return steps
