import json
from copy import deepcopy
from datetime import datetime, timezone, timedelta

import httpx
import pytest
from sqlalchemy import select, func

from test_phase0 import client, db
from models import Evidence, Finding, Advisory, Applicability
from seed import seed
from public_advisories import (CVE, ALIAS, URLS, read_cache, sync, epss, kev, osv, nvd)
from software_review import parse_row, review, assigned
from intelligence import FIXTURE


def test_persistence(client,db):
    seed(db)
    path = "/intelligence"
    body = {"fixture":"software-lab-v1"}
    assert client.post(path+"/runs",json={**body,"host":"ignored"}).status_code==422
    first = client.post(path+"/runs",json=body).json()
    assert first["errors"]==[]
    assert len(first["technology_ids"])==16
    assert len(first["decision_ids"])==6
    decisions = client.get(path+"/vulnerabilities").json()
    assert {d["state"] for d in decisions} == {"Affected","Unaffected","Potentially affected","Insufficient evidence"}
    hit, = client.get(path+"/vulnerabilities?state=Affected").json()
    assert len(hit["evidence"])==2
    assert client.get(path+"/vulnerabilities/"+hit["id"]).json()==hit
    assert client.get(path+"/technologies/"+hit["evidence"][0]["id"]).json()==hit["evidence"][0]
    assert client.get(path+"/advisories/"+CVE).json()==client.get(path+"/advisories/"+ALIAS).json()
    assert client.get(path+"/status").json()["providers"]["osv"]["available"]
    repeat = client.post(path+"/runs",json=body).json()
    assert repeat["decision_ids"]==first["decision_ids"]
    assert db.scalar(select(func.count()).select_from(Advisory))==1
    assert db.scalar(select(func.count()).select_from(Applicability))==6
    assert db.scalar(select(func.count()).select_from(Finding))==6
    assert db.scalar(select(func.count()).select_from(Evidence))==23
    asset = next(a for a in client.get("/assets").json() if a["hostname"]=="uat.violet.example")
    assert client.get("/scope/check",params={"asset_id":asset["id"],"organisation_id":asset["owner_id"]}).json()["active_allowed"] is False


def record(**changes):
    raw = json.loads(FIXTURE.read_text().splitlines()[0])
    return parse_row(json.dumps({**raw, **changes}))


def test_declaration_and_unknown():
    assert record()[1]["purl"]=="pkg:pypi/requests"
    assert record(version=None)[1]["verification"]=="Unknown"
    assert record(declaration={"dependency":"requests-toolbelt"})[1]["product"]=="Requests Toolbelt"
    assert not assigned(*record(declaration={"dependency":"requests-toolbelt"}),read_cache()["sources"])
    for invalid in [{"host":"localhost"},{"synthetic":False},{"source":"dynamic"},{"version":"bad value"}]:
        with pytest.raises(ValueError):
            record(**invalid)


@pytest.mark.parametrize("version,expected",[("2.9.0","Affected"),("2.32.0","Unaffected"),
    ("2.32.1","Unaffected"),("2.32.0rc1","Insufficient evidence"),("unknown","Insufficient evidence"),
    ("2.31.0+build","Insufficient evidence"),(None,"Insufficient evidence")])
def test_release(version,expected):
    assert review([record(version=version, prerequisite=True)],read_cache()["sources"])["state"]==expected


def test_uncertainty():
    data = read_cache()["sources"]
    assert review([record(),record(version="2.25.0")],data)["conflicts"]
    assert review([record(distribution="Debian demo")],data)["missing"]
    assert review([record(version="2.29.0")],data)["state"]=="Potentially affected"
    for provider,key,value in [("osv","withdrawn","2025-01-01"),("nvd","status","Rejected"),
                               ("nvd","has_configuration",True),("osv","ranges",[])]:
        changed=deepcopy(data)
        changed[provider]["data"][key]=value
        assert review([record()],changed)["state"]=="Insufficient evidence"


def test_offline_fallback(tmp_path,monkeypatch):
    path=tmp_path/"cache.json"
    original=read_cache()
    original["sources"]["osv"]["retrieved"]=(datetime.now(timezone.utc)-timedelta(days=10)).isoformat()
    path.write_text(json.dumps(original))
    requests=[]
    def fail(request):
        requests.append(str(request.url))
        return httpx.Response(503)
    result=sync(path, httpx.MockTransport(fail), lambda seconds: None)
    assert result["sources"]==original["sources"] and len(result["errors"])==5
    assert len(requests)==10 and set(requests)==set(URLS.values())
    monkeypatch.setattr("intelligence.cache",lambda:result)
    from intelligence import status
    assert status()["providers"]["osv"]["stale"]
    result["sources"]["epss"]["data"]["probability"]=2
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):
        read_cache(path)


def test_provider_validation(tmp_path):
    for adapter,bad in [(epss,{"status":"OK","data":[{"cve":CVE,"epss":"1.1","percentile":"0"}]}),
                        (osv,{"id":ALIAS,"aliases":["wrong"]}), (kev,{"count":1,"vulnerabilities":[]}),
                        (nvd,{"vulnerabilities":[{"cve":{"id":"invalid"}}]})]:
        with pytest.raises(ValueError):
            adapter(bad)
    redirect=httpx.MockTransport(lambda request:httpx.Response(302,headers={"Location":"https://invalid.example"}))
    assert sync(tmp_path/"empty.json",redirect,lambda _:None)["sources"]=={}


def test_review_rejects_modified_input(client, db, tmp_path, monkeypatch):
    seed(db)
    path = tmp_path/"lab.jsonl"
    path.write_bytes(FIXTURE.read_bytes()+b"\n")
    monkeypatch.setattr("intelligence.FIXTURE", path)
    response = client.post("/intelligence/runs",json={"fixture":"software-lab-v1"})
    assert response.status_code == 422
    assert client.get("/intelligence/runs").json() == []
