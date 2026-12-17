"""Offline graph replay. Ground truth is loaded after both snapshots are built."""
import json
from statistics import median
from time import perf_counter

from observations import ROOT
from supply import build


def compare(actual,expected):
    common=len(actual & expected)
    return dict(predictions=len(actual),support=len(expected),precision=common/max(1,len(actual)),
                recall=common/max(1,len(expected)),extra=sorted(actual-expected),missed=sorted(expected-actual))


def score(snapshot,labels,timing):
    edges=[e for e in snapshot["edges"] if e["relation"] in ("Includes","Uses")]
    predicted={e["id"]:e["state"] for e in edges}
    expected={k:c for c in ("Confirmed","Inferred","Unknown") for k in labels[c].split()}
    correct=[k for k,v in expected.items() if predicted.get(k)==v]
    impact={i["path"][0]+"~"+i["component"]+"~"+i["advisory"] for i in snapshot["impacts"]
            if i["status"]=="Potential impact"}
    truth={key+"~"+v for key,items in labels["impact"].items() for v in items}
    complete=[e["id"] for e in edges if all(v.get("observed") and v.get("source") and v.get("id")
              and v.get("record") and v["signal"]!="missing" for v in e["evidence"])
              and e["target"]!="absent" and e["evidence"]]
    return dict(extraction=compare(set(predicted),set(expected)),classification_accuracy=len(correct)/len(expected),
        incorrect={k:predicted.get(k) for k in expected if k not in correct},
        impact=compare(impact,truth),review_only=sum(i["status"]=="Review required" for i in snapshot["impacts"]),
        prevented=snapshot["duplicates"],expected_duplicates=labels["duplicates"],
        remaining_duplicates=len(edges)-len(predicted),duplicate_prevention=snapshot["duplicates"]/labels["duplicates"],
        evidence_completeness=len(complete)/len(edges),incomplete=sorted(set(predicted)-set(complete)),
        nodes=len(snapshot["nodes"]),edges=len(snapshot["edges"]),cycles=snapshot["cycles"],
        shared_providers=sum(p["concentration"]>1 for p in snapshot["providers"]),median_ms=timing)


if __name__=="__main__":
    cases={}
    for mode in ("demo","held"):
        samples=[]
        for _ in range(25):
            start=perf_counter()
            snapshot=build(mode)
            samples.append((perf_counter()-start)*1000)
        cases[mode]=(snapshot,round(median(samples),4))
    truth=json.loads((ROOT/"datasets/ground_truth/supply.json").read_text())
    report={m:score(d,truth[m],t) for m,(d,t) in cases.items()}
    (ROOT/"evaluation/supply-results.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(report)
