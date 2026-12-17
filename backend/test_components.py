import socket
from copy import deepcopy

import pytest
from sqlalchemy import select, func

from component_lab import catalogue, inputs, exercise, parse_component, release, in_interval
from catalogue_sync import select_records
from models import Advisory, Applicability, Evidence, Technology
from seed import seed
from test_phase0 import client,db


def test_input_profiles_offline(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Inventory attempted a network request")
    monkeypatch.setattr(socket,"getaddrinfo",forbidden)
    monkeypatch.setattr(socket.socket,"connect",forbidden)
    rows=inputs("demo")
    assert {r["source"] for r in rows}=={"os","http","cyclonedx","npm","python","container"}
    components, matched=exercise("demo")
    assert components["d06"][1]["purl"] is None
    assert components["d07"][1]["purl"].startswith("pkg:deb/")
    assert components["d04"][1]["purl"]=="pkg:npm/axios"
    assert components["d02"][1]["purl"]=="pkg:pypi/jinja2"
    assert len(matched)==28
    assert {r["state"] for k,r in matched.items() if k[0]=="d03"}=={"Insufficient evidence"}
    assert all(r["missing"] for k,r in matched.items() if k[0]=="d08")
    row=deepcopy(rows[0])
    row["data"]["requirement"]="requests @ https://invalid.example/file"
    with pytest.raises(ValueError):
        parse_component(row)
    row=deepcopy(rows[1])
    row["data"]["components"][0]["externalReferences"]=[{"url":"https://invalid.example/"}]
    assert parse_component(row)["product"]=="jinja2"
    row["data"]["components"][0]["purl"]="pkg:pypi/unrelated"
    with pytest.raises(ValueError):
        parse_component(row)


def test_alias_and_boundaries():
    records=catalogue()["records"]
    assert len({r["alias"] for r in records})==len({r["id"] for r in records})==20
    assert release("2.10.0","npm")>release("2.9.0","npm")
    assert release("2.10","pypi")==release("2.10.0","pypi")
    with pytest.raises(ValueError):
        release("3.1.0-rc1","npm")
    with pytest.raises(ValueError):
        release("1.0+demo","pypi")
    for ecosystem in ("npm","pypi"):
        lower, upper = release("1.0.0",ecosystem), release("1.10.0",ecosystem)
        assert in_interval(lower,lower,upper)
        assert not in_interval(upper,lower,upper)
        assert in_interval(release("1.9.0",ecosystem),lower,upper)
        with pytest.raises(ValueError):
            in_interval(lower,upper,lower)


def test_public_record_rules():
    row=catalogue()["records"][0]
    sample={"id":row["alias"],"aliases":[row["id"]],"modified":row["modified"],
            "affected":[{"package":{"ecosystem":"PyPI","name":"requests"},"ranges":row["ranges"]}]}
    def accepted(*items):
        return select_records({"vulns":items},("PyPI","requests"))
    assert len(accepted(sample,sample))==1
    assert not accepted(dict(sample,withdrawn="2026-01-01"))
    assert not accepted(dict(sample,aliases=[row["id"],"CVE-2022-12345"]))


def test_component_replay(client,db):
    seed(db)
    body={"fixture":"components-v1"}
    path="/intelligence"
    assert client.post(path+"/runs",json={**body,"path":"input.json"}).status_code==422
    first=client.post(path+"/runs",json=body).json()
    assert not first["errors"]
    assert len(first["technology_ids"])==9
    assert len(first["decision_ids"])==28
    results=client.get(path+"/vulnerabilities").json()
    assert {r["state"] for r in results}=={"Affected","Unaffected","Potentially affected","Insufficient evidence"}
    assert len(client.get(path+"/catalogue").json()["records"])==20
    for decision in results:
        assert decision["advisory"] in decision["evidence"][0]["relationships"]
        assert decision["evidence"][0]["original"]["synthetic"]
    row=results[0]
    assert client.get(path+"/advisories/"+row["aliases"][0]).json()["identifier"]==row["advisory"]
    repeat=client.post(path+"/runs",json=body).json()
    assert first["decision_ids"]==repeat["decision_ids"]
    for model,size in [(Technology,9),(Applicability,28),(Advisory,20),(Evidence,16)]:
        assert db.scalar(select(func.count()).select_from(model))==size
    assert client.get(path+"/vulnerabilities?run_id="+first["id"]).json()==results
