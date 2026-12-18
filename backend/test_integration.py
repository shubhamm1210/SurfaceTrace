"""Isolated PostgreSQL schemas, including HTTP boundary and durable evidence checks."""
from uuid import UUID

import pytest
from sqlalchemy import select, func

import discovery
import pipeline
from initialize import demonstration, upstream
from models import (AdvisorySnapshot, Applicability, Asset, AuthorisedScope, Dependency,
                    Evidence, MonitorEvent, PriorityFinding, SupplyRun, Technology, Website)
from seed import seed
from test_phase0 import client, db


def blocked(client, endpoint, **body):
    response = client.post("/" + endpoint + "/runs", json=body)
    assert response.status_code == 409, response.text
    assert response.json()["detail"]


def test_empty_seeded_and_partial(client, db):
    assert client.get("/relationships").json() == dict(nodes=[], edges=[], paths=[])
    summary = client.get("/priorities/summary").json()
    assert summary.pop("missing") and not any(summary.values())
    blocked(client, "discovery", fixture="violet-v1")
    blocked(client, "inventory", fixture="services-v1")
    for fixture in ("software-lab-v1", "components-v1"):
        blocked(client, "intelligence", fixture=fixture)
    blocked(client, "supply", fixture="supply-v1")
    blocked(client, "threats", action="Load cache")
    blocked(client, "priorities", fixture="violet-v1")
    blocked(client, "monitoring", mode="Manual")
    assert client.get("/monitoring").json()["runs"] == []
    seed(db)
    db.commit()
    blocked(client, "monitoring", mode="Manual")
    blocked(client, "supply", fixture="supply-v1")
    assert client.post("/intelligence/runs", json=dict(fixture="components-v1")).is_success
    graph = client.get("/relationships").json()
    assert sum(n["kind"] == "Component" for n in graph["nodes"]) == 9
    assert not any(n["kind"] in ("Provider", "Decision") for n in graph["nodes"])
    blocked(client, "priorities", fixture="violet-v1")
    assert client.get("/priorities").json() == []


def counts(db):
    return {model.__name__: db.scalar(select(func.count()).select_from(model))
            for model in (Asset, Evidence, Technology, Applicability, Website, Dependency,
                          AdvisorySnapshot, SupplyRun, PriorityFinding, MonitorEvent, AuthorisedScope)}


def test_repeat_and_trace(client, db, monkeypatch):
    demonstration(db)
    original = counts(db)
    demonstration(db)
    assert counts(db) == original
    assert original["AuthorisedScope"] == 0
    assert all(len(r.history) == 1 for r in db.scalars(select(PriorityFinding)))
    db.expire_all()
    def forbidden(*args, **kwargs):
        pytest.fail("Downstream attempted a fixture read")
    for target in ("component_lab.inputs", "component_lab.catalogue", "supply.build",
                   "threats.captured", "threats.baseline"):
        monkeypatch.setattr(target, forbidden)
    assert client.post("/priorities/runs", json=dict(fixture="violet-v1")).is_success
    assert client.post("/monitoring/runs", json=dict(mode="Manual")).json()["events"] == 0
    graph = client.get("/relationships").json()
    risk = next(r for r in client.get("/priorities").json() if r["score"] is not None)
    item = client.get("/priorities/" + risk["id"]).json()["history"][-1]
    evidence = item["evidence"]
    eid = evidence["technology"]["evidence_id"]
    assert evidence["records"][eid]["original"] == db.get(Evidence, UUID(eid)).observation
    baseline = db.get(Applicability, UUID(evidence["baseline"]["decision_id"]))
    assert db.get(Technology, baseline.technology_id).evidence_id == UUID(eid)
    assert evidence["public"] in db.get(AdvisorySnapshot, UUID(evidence["snapshot_id"])).sources["feed"]["records"]
    decision = evidence["component"]["id"] + "-" + risk["advisory"]
    assert any(e["target"] == decision and e["evidence"][0]["id"] == eid for e in graph["edges"])
    assert any(e["source"] == decision and e["target"] == "risk-" + risk["id"]
               and e["evidence"][0]["id"] == item["hash"] for e in graph["edges"])


def test_upstream_failure_and_recovery(client, db, monkeypatch):
    upstream(db)
    with monkeypatch.context() as patch:
        patch.setattr(discovery, "process", lambda *_: 1 / 0)
        failed = client.post("/discovery/runs", json=dict(fixture="violet-v1")).json()
        assert failed["status"] == "failed"
        blocked(client, "priorities", fixture="violet-v1")
        blocked(client, "monitoring", mode="Manual")
    upstream(db)
    assert pipeline.supply(db)
    assert client.post("/priorities/runs", json=dict(fixture="violet-v1")).is_success
    db.delete(db.scalar(select(Dependency)))
    db.commit()
    assert client.get("/supply/graph").json() == {}
    assert client.get("/relationships").json()["paths"] == []
    blocked(client, "priorities", fixture="violet-v1")


def test_saved_exposure_changes_propagate(client, db):
    demonstration(db)
    finding = next(f for f in db.scalars(select(PriorityFinding))
                   if f.history[-1]["score"] is not None and f.history[-1]["evidence"]["website"])
    original = finding.history[-1]["evidence"]["website"]
    site = db.get(Website, UUID(original["id"]))
    exposure = "internal" if original["exposure"] == "external" else "external"
    site.details = dict(site.details, exposure=exposure)
    db.commit()
    run = client.post("/monitoring/runs", json=dict(mode="Manual")).json()
    assert run["recalculated"]
    db.refresh(finding)
    before, after = finding.history
    assert before["evidence"]["website"] == original
    assert after["evidence"]["website"]["exposure"] == exposure
    assert before["score"] != after["score"] or before["interval"] != after["interval"]
    assert not client.post("/monitoring/runs", json=dict(mode="Manual")).json()["recalculated"]
