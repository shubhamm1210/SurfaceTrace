import pytest
from sqlalchemy.orm import Session
from fastapi import HTTPException
from db import engine
from initialize import upstream
from test_phase0 import client,db
import monitoring


def test_initial_and_replay(client,db):
    upstream(db)
    def run(mode):
        return client.post("/monitoring/runs",json={"mode":mode}).json()
    assert not client.get("/monitoring").json()["settings"]["external"]
    assert client.post("/monitoring/runs",json={"mode":"Scheduled"}).status_code==422
    assert client.post("/monitoring/settings",json=dict(seconds=1,enabled=True,external=False)).status_code==422
    assert run("Manual")["status"]=="Completed"
    events = client.get("/monitoring").json()["events"]
    assert sum(e["origin"] == "Public alert" for e in events) == 1
    assert all(e["kind"] == "Stale" for e in events if e["origin"] != "Public alert")
    second=run("Manual")
    assert second["events"]==0 and not second["recalculated"]
    assert run("Controlled replay")["events"]==14
    assert run("Controlled replay")["events"]==0
    e=client.get("/monitoring").json()["events"][0]
    assert client.post("/monitoring/events/"+e["id"],json={"status":"Acknowledged"}).status_code==200
    assert any(r["id"]==e["id"] and r["status"]=="Acknowledged" for r in client.get("/monitoring").json()["events"])


def test_overlapping_workers(db):
    monitoring.lock(db)
    with Session(engine) as other,pytest.raises(HTTPException) as denied:
        monitoring.lock(other)
    assert denied.value.status_code==409


def test_recovery(client,db,monkeypatch):
    upstream(db)
    with monkeypatch.context() as m:
        m.setattr(monitoring,"observe",lambda *args:1/0)
        assert monitoring.execute(db,"Manual")["status"]=="Failed"
    assert monitoring.execute(db,"Manual")["status"]=="Completed"


def test_relationship_graph(client,db):
    upstream(db)
    monitoring.execute(db,"Manual")
    graph=client.get("/relationships").json()
    keys={n["id"] for n in graph["nodes"]}
    assert len(keys)==len(graph["nodes"])
    assert all(e["source"] in keys and e["target"] in keys and e["evidence"] for e in graph["edges"])
    assert graph["paths"] and all(len(set(r["path"]))==len(r["path"])<=9 for r in graph["paths"])
