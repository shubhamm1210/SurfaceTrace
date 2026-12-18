import socket
from sqlalchemy import select,func

from models import SupplyRun,AuthorisedScope,Dependency
from seed import seed
from supply import build
from test_phase0 import db,client


def test_offline_paths(monkeypatch):
    def deny(*args):
        raise AssertionError("Unexpected network access")
    monkeypatch.setattr(socket,"getaddrinfo",deny)
    monkeypatch.setattr(socket.socket,"connect",deny)
    data=build("demo")
    assert data["cycles"]==[["d01","d02"]] and data["duplicates"]==2
    assert all(len(set(p["path"]))==p["depth"]+1<=7 for p in data["dependencies"])
    edges={e["id"]:e for e in data["edges"]}
    assert len(edges)==len(data["edges"])
    assert edges["hr~absent"]["state"]=="Unknown"
    assert len(edges["api~external"]["evidence"])==2
    assert edges["api~external"]["state"]=="Unknown"
    assert edges["cdn~cloud"]["state"]=="Confirmed"
    assert edges["web~cdn"]["state"]=="Inferred"
    assert next(r for r in data["providers"] if r["id"]=="cloud")["concentration"]==3
    assert all(x["applicability"]!="Unaffected" for x in data["impacts"])
    assert any(x["path"][:4]==["insights","api","d04","d09"] and not x["gaps"] for x in data["impacts"])


def test_supply_run(client,db):
    path="/supply/"
    post=lambda **kw:client.post(path+"runs",json={"fixture":"supply-v1",**kw})
    assert post().status_code==409
    seed(db)
    assert post().status_code==409
    assert client.post("/intelligence/runs",json={"fixture":"components-v1"}).status_code==200
    assert post(url="https://invalid.example").status_code==422
    assert post().json()["id"]==post().json()["id"]
    assert db.scalar(select(func.count()).select_from(SupplyRun))==1
    assert db.scalar(select(func.count()).select_from(Dependency))==1
    assert db.scalar(select(func.count()).select_from(AuthorisedScope))==0
    get=lambda suffix:client.get(path+suffix)
    assert len(get("providers").json())==9
    assert get("providers/cloud").json()["incoming"]
    assert get("providers/invalid").status_code==404
    assert get("dependencies?root=checkout&depth=7").status_code==422
    assert len(get("dependencies?root=checkout&depth=1").json())==1
    assert len(get("components").json())==8
    assert len(get("impacts?status=Potential%20impact").json())==8
    assert len(get("graph").json()["nodes"])==47
