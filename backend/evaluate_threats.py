"""Offline replay using a disposable PostgreSQL schema and a rolled back transaction."""
import json
from statistics import median
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import httpx
from sqlalchemy import select,text
from sqlalchemy.orm import Session

from db import engine
from models import Base, IntelligenceAlert
from observations import ROOT
from threat_changes import captured, demonstration_changes as changes, replay
from threat_feed import collect,baseline
from threats import save


def measure(found,expected):
    correct=len(found & expected)
    return dict(expected=len(expected),predicted=len(found),precision=correct/max(1,len(found)),
                recall=correct/max(1,len(expected)),missed=sorted(expected-found),extra=sorted(found-expected))


def evaluate():
    before,after=replay()
    samples=[]
    for _ in range(25):
        start=perf_counter()
        events=changes(before,after)
        samples.append((perf_counter()-start)*1000)
    with engine.connect() as conn, conn.begin() as transaction:
        schema="replay_"+uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn,join_transaction_mode="create_savepoint") as db:
            save(db,before,None,0)
            save(db,after,before,1)
            first=list(db.scalars(select(IntelligenceAlert.id)))
            save(db,after,before,2)
            alerts=list(db.scalars(select(IntelligenceAlert)))
            duplicates=len(set(a.id for a in alerts)-set(first))
            found={(a.event["advisory"],a.event["category"]) for a in alerts}
            complete=sum(bool(a.event["inventory"] and a.event["source"].get("sha256")
                and a.event["source"].get("retrieved") and a.event["before"] and a.event["after"]
                and all(m["observation"] and m["decision"]["reason"] for m in a.event["inventory"]))
                for a in alerts)
        transaction.rollback()
    prior=baseline()
    with patch("threat_feed.retrieve",side_effect=httpx.ConnectError("synthetic outage")):
        failed=collect(prior)
    recovered=captured()
    alerts_after=changes(failed,recovered)
    labels=json.loads((ROOT/"datasets/ground_truth/threats.json").read_text())["expected"]
    return dict(synthetic=True,records=len(after["records"]),unchanged=len(after["records"])-len({e["advisory"] for e in events}),
        changes=measure({(e["advisory"],e["category"]) for e in events},{(k,c) for k,c,_ in labels}),
        relevant_alerts=measure(found,{(k,c) for k,c,relevant in labels if relevant}),
        replayed_alerts=len(first),duplicate_rows=duplicates,prevention=1-duplicates/max(1,len(first)),
        evidence_complete=complete,evidence_rate=complete/max(1,len(alerts)),median_ms=round(median(samples),4),
        outage=dict(failed_requests=sum(s["status"]=="ConnectError" for s in failed["sources"].values()),
                    preserved=failed["records"]==prior["records"],false_changes=len(changes(prior,failed)),
                    recovered_sources=sorted({p for r in recovered["records"] for p,s in r["as_of"].items()
                                              if s["status"]=="ok"}),
                    recovered_events=[(e["advisory"],e["category"]) for e in alerts_after]))


if __name__=="__main__":
    result=json.dumps(evaluate(),indent=2)
    (ROOT/"evaluation/threat-results.json").write_text(result+"\n",encoding="utf8")
    print(result)
