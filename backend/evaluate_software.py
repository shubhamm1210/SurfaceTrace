"""Offline, preassigned exercise. Ground truth is opened only after inference."""
from collections import defaultdict
from time import perf_counter
import json

from observations import ROOT
from public_advisories import read_cache, digest
from software_review import parse_row, assigned, review

STATES = ["Affected", "Unaffected", "Potentially affected", "Insufficient evidence"]
directory = ROOT/"evaluation"


def scores(predicted, expected):
    tp = len(predicted & expected)
    return dict(support=len(expected), fp=len(predicted-expected), fn=len(expected-predicted),
                precision=tp/max(1,len(predicted)), recall=tp/max(1,len(expected)),
                f1=2*tp/max(1,len(predicted)+len(expected)))


def evaluate(labels, predicted, milliseconds):
    cases = {h for h,v in labels.items() if v[2]}
    per_class = {s:scores({h for h in cases if predicted.get(h)==s},
                          {h for h in cases if labels[h][2]==s}) for s in STATES}
    binary = scores({h for h,v in predicted.items() if v=="Affected"},
                    {h for h,v in labels.items() if v[2]=="Affected"})
    return dict(per_class=per_class, macro_f1=sum(c["f1"] for c in per_class.values())/4,
                binary=binary, false_positive_rate=binary["fp"]/(len(labels)-binary["support"]),
                false_negative_rate=binary["fn"]/binary["support"],
                uncertain=sum(v in STATES[2:] for v in predicted.values()),
                candidate_recall=len(cases & predicted.keys())/len(cases),
                errors={k:dict(expected=v[2],actual=predicted.get(k))
                        for k,v in labels.items() if v[2]!=predicted.get(k)},
                milliseconds=round(milliseconds,3))


def benchmark():
    sources = read_cache()["sources"]
    lines = (directory/"software.jsonl").read_bytes().splitlines()
    start = perf_counter()
    baseline = {}
    for line in lines:
        raw=json.loads(line)
        if "requests" in next(iter(raw["declaration"].values())).lower():
            baseline[raw["host"].split(".")[0]]="Affected"
    elapsed_a = 1000*(perf_counter()-start)
    start = perf_counter()
    groups, candidate = defaultdict(list), defaultdict(list)
    for line in lines:
        row, info = parse_row(line)
        key=row.host.split(".")[0]
        groups[key].append((row,info))
        if assigned(row,info,sources):
            candidate[key].append((row,info))
    decisions = {k:review(rows,sources) for k,rows in candidate.items()}
    predicted = {k:v["state"] for k,v in decisions.items()}
    elapsed_b = 1000*(perf_counter()-start)
    labels = json.loads((ROOT/"datasets/ground_truth/software.json").read_text())
    expected = {(k,v[0]) for k,v in labels.items() if v[0]}
    mapped = {(k,t["key"]) for k,pairs in groups.items() for r,t in pairs if t["key"]}
    verifiable = {k:v[1] for k,v in labels.items() if v[1]}
    exact = sum({t["version"] for r,t in groups[k] if t["verification"]=="Declared"}=={v}
                for k,v in verifiable.items())
    complete = sum(bool(d["reason"] and d["matched"] and all(r.at and r.source and r.declaration
                   for r,t in candidate[k])) for k,d in decisions.items())
    return dict(snapshot=digest(sources), rows=len(lines), cases=len(labels), candidates=len(candidate),
        identification=scores(mapped,expected), identity_accuracy=sum(
        {t["key"] for r,t in groups[k]}=={v[0]} for k,v in labels.items())/len(labels),
        verifiable_versions=len(verifiable), exact_version_accuracy=exact/len(verifiable),
        evidence_completeness=complete/sum(bool(v[2]) for v in labels.values()),
        A=evaluate(labels,baseline,elapsed_a), B=evaluate(labels,predicted,elapsed_b))


if __name__ == "__main__":
    output=json.dumps(benchmark(),indent=2)
    (directory/"software-results.json").write_text(output+"\n", encoding="utf-8")
    print(output)
