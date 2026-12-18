import httpx
import pytest

import threat_feed
from threat_changes import demonstration_changes as changes,captured,replay
from test_phase0 import client,db


def test_replay_and_review(client,db,monkeypatch):
    from initialize import supply_demo
    from seed import seed
    seed(db)
    supply_demo(db)
    def deny(*args,**kwargs):
        pytest.fail("Unexpected network call")
    monkeypatch.setattr(threat_feed,"retrieve",deny)
    post=lambda action:client.post("/threats/runs",json=dict(action=action))
    assert client.post("/threats/runs",json={"action":"Sync providers","url":"https://invalid.example"}).status_code==422
    for action in ("Load cache","Controlled replay"):
        assert post(action).status_code==200
    public=client.get("/threats").json()
    assert len(public["feed"]["records"])==21 and len(public["alerts"])==1
    replay_url="/threats?series=replay-v1"
    result=client.get(replay_url).json()
    assert len(result["changes"])==8 and len(result["alerts"])==7
    a=result["alerts"][0]
    path="/threats/alerts/"+a["id"]
    assert client.post(path,json={"status":"Closed"}).status_code==422
    assert client.post(path,json={"status":"Acknowledged"}).status_code==200
    assert post("Controlled replay").status_code==200
    again=client.get(replay_url).json()
    assert len(again["alerts"])==7 and len(again["snapshots"])==2
    assert next(r for r in again["alerts"] if r["id"]==a["id"])==dict(a,status="Acknowledged")
    assert client.get("/threats").json()==public


def test_failure_carry_forward(monkeypatch):
    def offline(*args,**kwargs):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(threat_feed,"retrieve",offline)
    prior=captured()
    failed=threat_feed.collect(prior)
    assert failed["records"]==prior["records"]
    assert not changes(prior,failed)
    assert all(m["status"]=="ConnectError" for m in failed["sources"].values())


def test_reassessment():
    events=changes(*replay())
    event=next(e for e in events if e["category"]=="Affected versions")
    assert event["inventory"][0]["previous"]=="Affected"
    assert event["inventory"][0]["decision"]["state"]=="Unaffected"
    assert event["inventory"][0]["paths"]
    assert not changes(captured(),captured())
    assert len({e["fingerprint"] for e in events})==8
