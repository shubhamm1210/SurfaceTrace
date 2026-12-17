import json
import pytest
from defusedxml.common import DefusedXmlException
from sqlalchemy import select

from test_phase0 import db, client
from catalog_formats import decode, security
from catalog import classify, DEMO
from models import Evidence
from seed import seed


def test_inventory_and_replay(client, db):
    seed(db)
    url = "/inventory/runs"
    body = {"fixture":"services-v1"}
    assert client.post(url,json={**body,"url":"invalid"}).status_code == 422
    first = client.post(url,json=body).json()
    assert first["status"] == "completed" and first["duplicates"] == 1
    records = client.get("/inventory/operations").json()
    assert len(records) == 10
    assert len(client.get("/inventory/apis").json()) == 4
    assert len(client.get("/inventory/operations?protocol=GraphQL&limit=2").json()) == 2
    assert client.get("/inventory/operations?limit=0").status_code == 422
    ops = {o["operation"]:o for o in records}
    assert ops["GET /accounts"]["authentication"] == "Bearer"
    assert ops["GET /info"]["authentication"] == "none"
    assert ops["GET /list"]["authentication"] == "Not documented"
    assert ops["GET /list"]["issues"] == []
    assert ops["POST /accounts"]["issues"] == ["Version mismatch","Authentication mismatch"]
    assert ops["GetTransfer"]["protocol"] == "SOAP"
    assert ops["Query.hours"]["issues"] == ["Potentially undocumented"]
    assert all(o["runtime"] == "Unknown" for o in records)
    assert len(client.get("/inventory/operations?status=Observed%20only").json()) == 2
    assert all(o["issues"] for o in client.get("/inventory/findings").json())
    api = "/inventory/apis/" + ops["GET /accounts"]["api_id"]
    assert client.get(api).json()["name"] == "Accounts"
    assert len(client.get(api + "/operations").json()) == 4
    sites = {s["hostname"]:s for s in client.get("/inventory/websites").json()}
    assert len(sites) == 6
    assert sites["uat.violet.example"]["nonproduction_exposure"]
    assert not sites["www.violet.example"]["nonproduction_exposure"]
    assert sites["www.violet.example"]["first_seen"] < sites["www.violet.example"]["last_seen"]
    aid = sites["legacy.violet.example"]["asset_id"]
    explanation = client.get("/inventory/environments/"+aid).json()
    assert explanation["environment"] == "unknown" and explanation["conflicts"]
    originals = {str(e.id): e.observation for e in db.scalars(select(Evidence))}
    for op in records:
        for obs in op["observations"]:
            assert originals[obs["evidence"]]["name"] == op["name"]
    replay = client.post(url,json=body).json()
    assert replay["added"] == 0 and replay["duplicates"] == first["processed"]
    assert client.get("/inventory/operations").json() == records
    assert {str(e.id): e.observation for e in db.scalars(select(Evidence))} == originals


def test_environment_signals():
    from types import SimpleNamespace
    def row(**kwargs):
        return SimpleNamespace(id="ref", observation=kwargs)
    assert classify("www.demo.example", [])["environment"] == "unknown"
    assert classify("qa.demo.example", [])["environment"] == "unknown"
    assert classify("qa.demo.example", [row(tier="qa")])["environment"] == "qa"
    result = classify("dev.demo.example", [row(environment="production")])
    assert result["environment"] == "production" and result["conflicts"] == ["development"]
    assert classify("demo.example", [row(environment="uat"),row(environment="sandbox")])["environment"] == "unknown"


def test_security_groups():
    schemes = {"a":{"type":"apiKey"},"b":{"type":"http","scheme":"bearer"}}
    assert security([{},{"a":[],"b":[]}],schemes) == "API key + Bearer or none"
    assert security([],schemes) == "none"
    with pytest.raises(ValueError):
        security(None, schemes)


def test_optional_auth_and_required_combinations():
    from catalog import compare
    observed = dict(source="gateway", auth="Basic", version="1")
    declared = dict(source="swagger", auth="Basic or none", version="1")
    assert compare([declared, observed])["issues"] == []
    assert compare([declared, {**observed, "auth":"none"}])["issues"] == []
    both = {**declared, "auth":"Basic + API key"}
    assert compare([both, observed])["issues"] == ["Authentication mismatch"]


def test_reject_untrusted_documents():
    records = [json.loads(s) for s in DEMO.read_text().splitlines()]
    xml = next(r for r in records if r["source"] == "wsdl")
    with pytest.raises(DefusedXmlException):
        decode(json.dumps({**xml,"document":'<!DOCTYPE x [<!ENTITY y SYSTEM "file:///invalid">]><x/>'}))
    with pytest.raises(ValueError):
        decode(json.dumps({**xml,"document":'<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"><import/></definitions>'}))
    doc = next(r for r in records if r["source"] == "openapi")
    for change in [{"host":"localhost"},{"synthetic":False},{"base":"//bad"},
                   {"document":{"$ref":"https://invalid.example"}},{"extra":"field"}]:
        with pytest.raises(ValueError):
            decode(json.dumps({**doc, **change}))
