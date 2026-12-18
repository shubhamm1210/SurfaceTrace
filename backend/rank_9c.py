"""Supplementary ranking-only sensitivity check. Do not change prompts or thresholds."""
import argparse
import csv
import json
from pathlib import Path

from evaluate_9c import ROOT, inputs
import local_ai as ai
from retrieval import search
from score_9c import retrieval_scores


def compare():
    version = ai.provider.versions()[ai.EMBED]
    rows = []
    for line in (ROOT / "cases.jsonl").read_text().splitlines():
        case = json.loads(line)
        if case["split"] != "held":
            continue
        _, docs = inputs(case)
        row = {"id": case["id"]}
        for method, model in (("lexical", None), ("semantic", version)):
            ranked = search(case["query"], docs, model, 2, threshold=-1)
            # Zero-overlap lexical ties provide no evidence of a match.
            row[method] = [d["id"] for d in ranked if model or d["similarity"] > 0]
        rows.append(row)
    with (ROOT / "worksheet.csv").open() as f:
        truth = {r["case"]: r for r in csv.DictReader(f)}
    return dict(model=version, rows=rows,
                metrics={k: retrieval_scores(rows, truth, k) for k in ("lexical","semantic")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = compare()
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
