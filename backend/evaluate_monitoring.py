"""Offline evaluation. Read local run history and exercise the replay in a rolled-back schema."""
import json
from statistics import median
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi import HTTPException
from sqlalchemy import select,text
from sqlalchemy.orm import Session

from db import engine
from models import Base,MonitorRun
from monitoring import execute,lock
from monitor_delta import replay,compare
from observations import ROOT
from relationships import project
from threat_changes import captured,demonstration_changes as changes
from threat_feed import collect


def metrics(actual,truth):
    hits=len(actual & truth)
    return dict(expected=len(truth),predicted=len(actual),precision=hits/max(1,len(actual)),
                recall=hits/max(1,len(truth)),missed=sorted(truth-actual),extra=sorted(actual-truth))


def evaluate():
    old,new=replay()
    times=[]
    for _ in range(100):
        start=perf_counter()
        events=compare(old,new,"Controlled replay")
        times.append(1000*(perf_counter()-start))
    with Session(engine) as db:
        graph=project(db)
        jobs=[r.details for r in db.scalars(select(MonitorRun).where(
            MonitorRun.details["mode"].astext=="Scheduled").order_by(MonitorRun.created_at))]
    with engine.connect() as conn,conn.begin() as tx:
        schema="monitor_eval_"+uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn,join_transaction_mode="create_savepoint") as db,Session(engine) as contender:
            lock(db)
            try:
                lock(contender)
                blocked=False
            except HTTPException as exc:
                blocked=exc.status_code==409
            first=execute(db,"Controlled replay")
            second=execute(db,"Controlled replay")
            assert first["status"]==second["status"]=="Completed"
        tx.rollback()
    with patch("threat_feed.retrieve",side_effect=httpx.ConnectError("controlled outage")):
        prior=captured()
        failed=collect(prior)
    labels=json.loads((ROOT/"datasets/ground_truth/monitoring.json").read_text())
    truth=set(labels["events"])
    edges={(e["source"],e["target"],e["relation"]) for e in graph["edges"]}
    wrong=[r for r in labels["relationships"] if (tuple(r[:3]) in edges)!=r[3]]
    key=lambda e:e["kind"]+":"+e["entity"]
    return dict(before=len(old),after=len(new),detection=metrics({key(e) for e in events},truth),
        alerts=metrics({key(e) for e in events if e["relevant"]},truth-set(labels["informational"])),
        evidence_complete=sum(bool(e["source"] and (e["current"] or e["previous"])["observed"]) for e in events),
        first_events=first["events"],duplicate_events=second["events"],
        prevention=1-second["events"]/first["events"],median_diff_ms=round(median(times),5),
        overlap_rejected=blocked,provider_failures=len(failed["sources"]),
        retained=failed["records"]==prior["records"],false_provider_changes=len(changes(prior,failed)),
        graph=dict(nodes=len(graph["nodes"]),edges=len(edges),paths=len(graph["paths"]),
            cases=len(labels["relationships"]),accuracy=1-len(wrong)/len(labels["relationships"]),incorrect=wrong,
            evidenced_edges=sum(bool(e["evidence"] and e["state"]) for e in graph["edges"])),
        scheduled=dict(executions=len(jobs),success_rate=sum(j["status"]=="Completed" for j in jobs)/len(jobs) if jobs else None,
            runs=[{k:j.get(k) for k in ("started","finished","status","records","events","recalculated")} for j in jobs]))


if __name__=="__main__":
    report=json.dumps(evaluate(),indent=2)
    (ROOT/"evaluation/monitoring-results.json").write_text(report+"\n",encoding="utf8")
    print(report)
