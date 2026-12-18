from sqlalchemy import select
from models import PriorityFinding
from priorities import calculate,persist,sources
from risk_policy import assess
from initialize import upstream
from test_phase0 import db,client


def test_policy():
    def case(state="Affected",epss=.2,kev=False,exposure="external"):
        return assess(state,8,epss,kev,exposure,"Critical",3)
    assert case()["score"]==79
    assert case(kev=True)["score"]==case(epss=.9,kev=True)["score"]==95
    assert case(exposure="unknown")["interval"]==[59,79]
    for state in ("Unaffected","Potentially affected","Insufficient evidence"):
        assert case(state)["score"] is None


def test_risk_workflow(client,db):
    upstream(db)
    path="/priorities"
    assert client.post(path+"/runs",json={"fixture":"violet-v1","host":"example"}).status_code==422
    for _ in range(2):
        assert client.post(path+"/runs",json={"fixture":"violet-v1"}).status_code==200
    rows=client.get(path).json()
    assert len({r["id"] for r in rows})==len(rows)>=30
    assert all(r["score"] is None for r in rows if r["applicability"]!="Affected")
    assert all(len(r.history)==1 for r in db.scalars(select(PriorityFinding)))
    url=path+"/"+rows[0]["id"]
    first=client.get(url).json()["history"]
    assert client.post(url,json={"status":"Fixed"}).status_code==422
    assert client.post(url,json={"status":"Resolved"}).status_code==200
    assert client.get(url).json()["history"]==first


def test_intelligence_revision(db,monkeypatch):
    upstream(db)
    feed,graph,history=sources(db)
    monkeypatch.setattr("priorities.sources",lambda db:(feed,graph,history))
    persist(db,calculate(db))
    entry=next(r for r in feed["records"] if r["id"]=="CVE-2019-10906")
    entry["kev"]["listed"]=True
    persist(db,calculate(db))
    persist(db,calculate(db))
    revised=[r for r in db.scalars(select(PriorityFinding)) if len(r.history)>1]
    assert len(revised)==1
    before,after=revised[0].history
    assert before["interval"][0]<after["interval"][0]
    assert before["evidence"]["public"]["kev"]["listed"] is False
