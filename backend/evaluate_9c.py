"""Host-only, offline Phase 9C evaluation. Never write to historical reports."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

from attribution import decide
from catalog import classify
import local_ai as ai
import retrieval

ROOT = Path(__file__).resolve().parents[1] / "evaluation" / "phase9c"


def inputs(case):
    rows, docs = [], []
    for i, record in enumerate(case["records"], 1):
        source = record.get("source", "catalog")
        rows.append(SimpleNamespace(id=UUID(int=i), source=source, observation=record,
                                    observed_at=datetime(2026, 1, 1, tzinfo=timezone.utc)))
        docs.append(ai.document(i, source, "2026-01-01", json.dumps(
            dict(host=case["host"], **record), sort_keys=True)))
    if case["kind"] == "ownership":
        label = decide(rows, False).classification
    else:
        label = classify(case["host"], rows)["environment"]
    return label, list(retrieval.unique(docs))


def redact(raw, classes):
    # Only closed-vocabulary JSON from the fictional suite may leave the process.
    try:
        obj = json.loads(raw)
        if (isinstance(obj, dict) and set(obj) <= {"classification", "action", "citations"}
                and obj.get("classification") in classes and obj.get("action") in ai.ACTIONS
                and isinstance(obj.get("citations"), list)
                and all(type(n) is int and abs(n) < 100 for n in obj["citations"])):
            return json.dumps(obj, separators=(",", ":"))
    except (ValueError, TypeError):
        pass
    return "[redacted]"


def generate(kind, docs, versions):
    classes = ai.CLASSES[kind] + ["abstain"]
    trace = {}
    args = ai.task(kind), docs, classes, ["confirm", "resolve"], versions
    ai.infer.cache_clear()
    try:
        choice, refs, _ = ai.choose(*args, trace=trace)
        trace.update(validated=choice.classification, citations=refs)
        _, _, warm = ai.choose(*args)
        if warm["cached"]:
            trace["cached_ms"] = warm["latency_ms"]
    except ai.ERRORS as exc:
        trace["error"] = type(exc).__name__
    if "raw" in trace:
        raw = trace.pop("raw")
        trace["raw_hash"] = sha256(raw.encode()).hexdigest()
        trace["raw_redacted"] = redact(raw, classes)
        if trace["raw_redacted"] != "[redacted]":
            proposal = json.loads(trace["raw_redacted"])
            trace["proposed"] = proposal["classification"]
            trace["numbers"] = proposal["citations"]
    return trace


def collect(case, versions):
    engine, docs = inputs(case)
    row = dict(id=case["id"], kind=case["kind"], engine=engine)
    query = case["query"]
    row["lexical"] = [d["id"] for d in retrieval.search(query, docs, count=2)]
    if versions:
        try:
            ranked = retrieval.search(query, docs, versions[ai.EMBED], 2)
            row["semantic"] = [d["id"] for d in ranked]
        except ai.ERRORS as exc:
            row["retrieval_error"] = type(exc).__name__
        row["plain"] = generate(case["kind"], docs, versions)
        if row.get("semantic"):
            row["retrieved"] = generate(case["kind"], ranked, versions)
    return row


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["dev", "held"], default="held")
    parser.add_argument("--offline-baseline", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    cases = ROOT / "cases.jsonl"
    versions = {} if args.offline_baseline else ai.provider.versions()
    report = dict(suite="9c-v1", split=args.split, versions=versions, context=ai.CTX,
                  cases_sha256=sha256(cases.read_bytes()).hexdigest(), rows=[])
    with args.output.open("x", encoding="utf8") as out:
        for line in cases.read_text().splitlines():
            case = json.loads(line)
            if case["split"] == args.split:
                report["rows"].append(collect(case, versions))
                print(case["id"], "complete", flush=True)
        # No worksheet access until the last proposal is frozen.
        from score_9c import score
        with (ROOT / "worksheet.csv").open() as f:
            truth = {r["case"]: r for r in csv.DictReader(f)}
        report["metrics"] = score(report["rows"], truth)
        json.dump(report, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    run()
