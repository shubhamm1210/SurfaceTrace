"""Phase 2 benchmark. Run in backend against local PostgreSQL."""
import json
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from catalog import process_catalog
from catalog_api import operations, environments, websites
from db import engine
from models import Base, Asset, Evidence
from observations import ROOT, identity

directory = ROOT / "evaluation"
source = directory / "services.jsonl"


def score(actual, expected):
    hits = len(actual & expected)
    return dict(support=len(expected), fp=len(actual-expected), fn=len(expected-actual),
                precision=hits/max(len(actual),1), recall=hits/max(len(expected),1),
                f1=2*hits/max(len(actual)+len(expected),1))


def evaluate(db):
    hosts = {identity(json.loads(line)["host"]) for line in source.read_text().splitlines()}
    for host in hosts:
        db.add(Asset(hostname=host, synthetic=True, environment="unknown", tracked=False))
    db.flush()
    start = perf_counter()
    run = process_catalog(db, source)
    env = {r.hostname:r.environment for r in environments(db)}
    rows = operations(db)
    ops = {r.name+"|"+r.operation:r for r in rows}
    sites = websites(db=db)
    elapsed = round(1000*(perf_counter()-start),2)
    repeat = process_catalog(db, source)
    evidence = {e.id:e for e in db.scalars(select(Evidence))}
    truth = json.loads((ROOT/"datasets/ground_truth/services.json").read_text())
    labels, expected = truth["environments"], truth["operations"]
    classes = {key:score({h for h,v in env.items() if v == key},
                         {h for h,v in labels.items() if v == key}) for key in sorted(set(labels.values()))}
    errors = {h:dict(expected=v, predicted=env.get(h)) for h,v in labels.items() if env.get(h)!=v}
    complete = {k for k,r in ops.items() if k in expected and r.observations and
                all(o.evidence in evidence and evidence[o.evidence].provenance == o.provenance
                    and evidence[o.evidence].asset_id == r.asset_id for o in r.observations)
                and len(r.observations) == (2 if expected[k][1]=="Matched" else 1)}
    return dict(input_rows=run.processed, rejected=run.errors, websites=len(sites),
                apis=len({r.api_id for r in rows}), operations=len(rows), classes=classes,
                environment_macro={m:sum(c[m] for c in classes.values())/len(classes)
                                   for m in ("precision","recall","f1")},
                environment_errors=errors, operation_metrics=score(set(ops),set(expected)),
                undocumented=score({k for k,r in ops.items() if "Potentially undocumented" in r.issues},
                                   {k for k,v in expected.items() if v[1]=="Observed only"}),
                authentication_accuracy=sum(k in ops and ops[k].authentication==v[0]
                                            for k,v in expected.items())/len(expected),
                comparison_errors=[k for k,v in expected.items() if k not in ops
                                   or [ops[k].authentication,ops[k].status]!=v],
                missing_operations=sorted(set(expected)-set(ops)), extra_operations=sorted(set(ops)-set(expected)),
                evidence_completeness=len(complete)/len(expected), evidence_rows=len(evidence),
                duplicates=run.duplicates, replay_added=repeat.added,
                replay_operation_delta=len(operations(db))-len(rows), milliseconds=elapsed)


if __name__ == "__main__":
    with engine.connect() as conn:
        tx = conn.begin()
        schema = "services_" + uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn) as db:
            output = json.dumps(evaluate(db), indent=2)
        tx.rollback()
    (directory/"services-results.json").write_text(output+"\n",encoding="utf-8")
    print(output)
