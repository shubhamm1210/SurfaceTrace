from datetime import datetime, timedelta, timezone
from uuid import uuid4, UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text, select
from sqlalchemy.orm import Session

from db import engine, session
from main import app
from models import Base, AuthorisedScope, Evidence, Asset
from seed import seed, fixtures


@pytest.fixture
def db():
    with engine.connect() as conn:
        tx = conn.begin()
        schema = "test_" + uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn, join_transaction_mode="create_savepoint") as local:
            yield local
        tx.rollback()


@pytest.fixture
def client(db):
    app.dependency_overrides[session] = lambda: db
    try:
        with TestClient(app) as api:
            yield api
    finally:
        app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/db").json() == {"status": "connected"}
    assert "access-control-allow-origin" not in client.get(
        "/health", headers={"Origin": "https://other.example"}).headers


def test_seed(db, client):
    assert client.get("/assets").json() == []
    seed(db)
    db.commit()
    first = client.get("/assets").json()
    seed(db)
    db.commit()
    assert first == client.get("/assets").json()
    assert len(first) == len(client.get("/evidence").json()) == 7
    assert all(a["synthetic"] for a in first)
    assert any(a["owner"] is None for a in first)
    assert {a["environment"] for a in first} == {"production", "uat", "development", "unknown"}
    assert sum(a["ownership"] == "owned" for a in first) == 5
    vendor = next(a for a in first if a["ownership"] == "third-party")
    assert vendor["environment"] == "unknown"
    original = client.get("/evidence", params={"asset_id": vendor["id"]}).json()[0]
    assert original["observation"]["environment"] == "third-party"
    assert next(a for a in first if not a["tracked"])["lifecycle"] == "legacy"


def payload(asset_id):
    return dict(asset_id=str(asset_id), synthetic=True, fixture="bank-v1")


@pytest.mark.parametrize("change", [{"synthetic": False}, {"synthetic": 1}, {"fixture": "other"},
    {"asset_id": "bad"}, {"observation": {"url": "https://invalid.example"}}])
def test_validation(client, change):
    assert client.post("/evidence", json=payload(uuid4()) | change).status_code == 422


def test_import(db, client):
    asset = Asset(hostname="www.violet.example", synthetic=True, tracked=True, environment="test")
    db.add(asset)
    db.commit()
    body = payload(asset.id)
    record = client.post("/evidence", json=body).json()
    assert record["observation"] == fixtures[asset.hostname]
    assert record["observed_at"].endswith("Z")
    db.expire_all()
    assert db.scalars(select(Evidence)).one().id == UUID(record["id"])
    assert client.post("/evidence", json=body).json() == record
    assert client.get("/evidence", params={"asset_id": str(asset.id)}).json() == [record]


def test_reject_unlisted(db, client):
    asset = Asset(hostname="other.example", synthetic=False, tracked=False, environment="unknown")
    db.add(asset)
    db.commit()
    assert client.post("/evidence", json=payload(asset.id)).status_code == 403
    assert client.post("/evidence", json=payload(uuid4())).status_code == 404


def test_scope(db, client):
    seed(db)
    assets = {a["hostname"]: a for a in client.get("/assets").json()}
    site = assets["www.violet.example"]
    org = site["owner_id"]

    def check(asset, expected=False):
        params = dict(organisation_id=org, asset_id=asset["id"])
        assert client.get("/scope/check", params=params).json() == {
            "in_scope": expected, "active_allowed": False}

    check(site)
    now = datetime.now(timezone.utc)
    grant = AuthorisedScope(organisation_id=UUID(org), asset_id=UUID(site["id"]),
                            synthetic=True, revoked=False, starts_at=now-timedelta(days=2),
                            expires_at=now+timedelta(days=1))
    db.add(grant)
    db.commit()
    check(site, True)
    check(assets["payments.vendor.example"])
    check(assets["excluded.violet.example"])
    grant.revoked = True
    db.commit()
    check(site)
    grant.revoked = False
    grant.expires_at = now-timedelta(days=1)
    db.commit()
    check(site)


def test_discovery(client, db):
    seed(db)
    body = {"fixture": "violet-v1"}
    assert client.post("/discovery/runs", json={**body, "url": "invalid"}).status_code == 422
    run = client.post("/discovery/runs", json=body).json()
    assert run["status"] == "partial" and len(run["errors"]) == 1
    assert client.get("/discovery/runs/" + run["id"]).json() == run
    assert len(client.get("/discovery/runs").json()) == 1
    assets = client.get("/assets?discovered=true").json()
    assert len(assets) == run["new_assets"] > 0
    assert len(client.get("/assets?discovered=false").json()) == 7
    shadow, = client.get("/assets?shadow=true&tracked=false&attribution=owned").json()
    assert shadow["hostname"] == "archive.violet.example"
    detail = client.get("/discovery/assets/" + shadow["id"] + "/attribution").json()
    assert detail["first_seen"] < detail["last_seen"]
    refs = client.get("/evidence?asset_id=" + shadow["id"]).json()
    assert len(detail["supporting"]) == 2
    assert set(detail["supporting"]) <= {r["id"] for r in refs}
    mapped = {a["hostname"]: a["attribution"] for a in assets}
    assert mapped["mail.violet.example"]["confidence"] == "conflicting"
    assert mapped["192.0.2.8"]["classification"] == "unknown"
    assert mapped["mirror.violet.example"]["classification"] == "unknown"
    repeat = client.post("/discovery/runs", json=body).json()
    assert repeat["new_assets"] == repeat["new_evidence"] == 0
    assert repeat["evidence_ids"] == run["evidence_ids"]
    assert repeat["duplicates"] == len(run["evidence_ids"]) + run["duplicates"]


@pytest.mark.parametrize("bad", ["localhost", "invalid.test", "127.0.0.1",
                                 "192.168.1.1", "a..example", "https://a.example"])
def test_boundaries(bad):
    from observations import identity
    with pytest.raises(ValueError):
        identity(bad)


def test_rollback_is_recorded(client, db, monkeypatch):
    seed(db)
    before = client.get("/assets").json()
    import discovery

    def fail(db, run):
        db.add(Asset(hostname="rollback.example", synthetic=True, tracked=False,
                     environment="unknown"))
        db.flush()
        raise ValueError("internal detail")

    monkeypatch.setattr(discovery, "process", fail)
    result = client.post("/discovery/runs", json={"fixture": "violet-v1"}).json()
    assert result["status"] == "failed" and "internal detail" not in str(result)
    assert client.get("/assets").json() == before
    assert client.get("/discovery/runs").json() == [result]


def test_normalisation_and_history(db, tmp_path):
    from discovery import process, decisions
    from models import DiscoveryRun
    from observations import identity

    assert identity("2001:0DB8:0:0::1") == "2001:db8::1"
    path = tmp_path / "history.jsonl"
    original = '{"synthetic":true,"source":"inventory","at":"2026-02-02T12:00:00Z",' \
               '"subject":"One.Example.","custodian":"violet"}'
    for row in [original, original.replace("02-02", "02-03")]:
        path.write_text(row)
        run = DiscoveryRun(synthetic=True, status="running")
        db.add(run)
        db.flush()
        process(db, run, path)
        assert run.new_evidence == 1
    assert run.new_assets == 0
    decision, = decisions(db).values()
    assert decision.first_seen < decision.last_seen
    assert decision.classification == "unknown" and not decision.shadow
