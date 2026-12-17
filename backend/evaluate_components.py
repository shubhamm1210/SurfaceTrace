"""Fixed public snapshot, equally informed methods, no labels until both finish."""
import json
from collections import Counter
from time import perf_counter
from statistics import median

from component_lab import exercise, catalogue, PIN
from observations import ROOT
from evaluate_software import scores, STATES


def truth():
    labels = json.loads((ROOT/"datasets/ground_truth/components.json").read_text())
    records = catalogue()["records"]
    expected = {}
    for case,(purl,codes) in labels["cases"].items():
        ids = sorted(r["id"] for r in records if r["purl"]==purl)
        for code,identifier in zip(codes,ids,strict=True):
            expected[case,identifier] = labels["legend"][code]
    return expected


def measure(naive):
    timings=[]
    for _ in range(25):
        start=perf_counter()
        components, decisions=exercise("benchmark",naive)
        timings.append((perf_counter()-start)*1000)
    return components, decisions, round(median(timings),4)


def score(output, expected, total):
    components, decisions, elapsed = output
    predicted = {k:v["state"] for k,v in decisions.items()}
    correct_pairs = set(expected)
    by_class = {s:scores({k for k in expected if predicted.get(k)==s},
                         {k for k,v in expected.items() if v==s}) for s in STATES}
    affected = scores({k for k,v in predicted.items() if v=="Affected"},
                      {k for k,v in expected.items() if v=="Affected"})
    definite = {k for k in expected if predicted.get(k) in ("Affected","Unaffected")}
    evidence = sum(bool(components[k[0]][0].get("observed") and
                        components[k[0]][0]["data"] and decisions.get(k,{}).get("reason"))
                   for k in expected)
    errors = [{"component":k[0],"advisory":k[1],"expected":expected.get(k),"predicted":predicted.get(k)}
              for k in sorted(correct_pairs|set(predicted)) if expected.get(k)!=predicted.get(k)]
    return dict(candidate=scores(set(predicted),correct_pairs), affected=affected,
        false_positive_rate=affected["fp"]/(total-affected["support"]),
        false_negative_rate=affected["fn"]/affected["support"],per_class=by_class,
        macro_f1=sum(c["f1"] for c in by_class.values())/len(by_class),
        abstentions=len(expected)-len(definite), abstention_rate=1-len(definite)/len(expected),
        definitive_coverage=len(definite)/len(expected),
        definitive_accuracy=sum(predicted[k]==expected[k] for k in definite)/max(1,len(definite)),
        evidence_completeness=evidence/len(expected), incorrect=errors, median_ms=elapsed)


def benchmark():
    a,b=measure(True),measure(False)
    assert a[0]==b[0]
    expected=truth()
    total=len(a[0])*len(catalogue()["records"])
    return dict(snapshot=PIN, components=len(a[0]), possible_pairs=total,
        candidate_cases=len(expected), distribution=dict(Counter(expected.values())),
        A=score(a,expected,total),B=score(b,expected,total))


if __name__=="__main__":
    report=benchmark()
    (ROOT/"evaluation/components-results.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    for k in ("A","B"):
        print(k, {field:v for field,v in report[k].items() if field!="incorrect"})
    print(report["distribution"],"B errors",report["B"]["incorrect"])
