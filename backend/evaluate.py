"""Run from backend with the native virtualenv. No HTTP or production inserts."""
import json
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select, text, func
from sqlalchemy.orm import Session

from db import engine
from discovery import process, decisions
from models import Base, Asset, DiscoveryRun, Evidence
from observations import ROOT

directory = ROOT / "evaluation"


def evaluate(db):
    def replay():
        run = DiscoveryRun(synthetic=True, status="running")
        db.add(run)
        db.flush()
        process(db, run, directory / "heldout.jsonl", directory / "reference.json")
        db.flush()
        return run

    start = perf_counter()
    run = replay()
    results = decisions(db)
    predictions = {a.hostname: results[a.id] for a in db.scalars(select(Asset))}
    elapsed = perf_counter() - start
    second = replay()
    truth = json.loads((ROOT / "datasets/ground_truth/heldout.json").read_text())
    hits = predictions.keys() & truth.keys()
    actual = {k: d.classification for k, d in predictions.items()}
    scores = {}
    for label in ["owned", "third-party", "unrelated", "unknown"]:
        found = {k for k, v in actual.items() if v == label}
        expected = {k for k, v in truth.items() if v[0] == label}
        tp = len(found & expected)
        scores[label] = dict(precision=tp / max(1, len(found)), recall=tp / max(1, len(expected)),
                             f1=2*tp / max(1, len(found)+len(expected)),
                             fp=len(found-expected), fn=len(expected-found))
    counts = dict(db.execute(select(Asset.hostname, func.count(Evidence.id)).join(
        Evidence).group_by(Asset.hostname)).all())
    expected_links = sum(v[1] for v in truth.values())
    return dict(rows=run.processed, rejected=len(run.errors), identities=len(truth),
                discovery_precision=len(hits)/max(1,len(predictions)), discovery_recall=len(hits)/len(truth),
                discovery_fp=len(predictions.keys()-truth.keys()), discovery_fn=len(truth.keys()-predictions.keys()),
                attribution=scores, macro={k:sum(v[k] for v in scores.values())/len(scores)
                                           for k in ("precision","recall","f1")},
                mismatches=sorted(k for k in hits if actual[k] != truth[k][0]),
                shadow_mismatches=sorted(k for k in hits if predictions[k].shadow != truth[k][2]),
                evidence_links=run.new_evidence, expected_links=expected_links,
                completeness=sum(min(counts.get(k,0),v[1]) for k,v in truth.items())/expected_links,
                duplicates=run.duplicates, replay_new_assets=second.new_assets,
                replay_new_evidence=second.new_evidence, milliseconds=round(elapsed*1000,2))


if __name__ == "__main__":
    with engine.connect() as conn:
        tx = conn.begin()
        schema = "benchmark_" + uuid4().hex
        conn.execute(text(f"CREATE SCHEMA {schema}"))
        conn.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(conn)
        with Session(conn) as db:
            report = evaluate(db)
        tx.rollback()
    output = json.dumps(report, indent=2)
    (directory / "results.json").write_text(output + "\n", encoding="utf-8")
    print(output)
