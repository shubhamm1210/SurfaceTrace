"""Host-only, fixed ownership replay. Scoring labels are opened after prediction."""
import json
from statistics import median
from types import SimpleNamespace
from time import perf_counter
from uuid import UUID

import psutil
from attribution import decide
import local_ai as ai
from observations import DEMO, ROOT, parse

OUT = ROOT/"evaluation"
CLASSES = ["owned","third-party","unrelated","unknown"]
TASK = ("Classify ownership. Both registrant and custodian must be present and agree. "
        "violet means owned, partner means third-party, other means unrelated. "
        "Otherwise unknown. Cite both declarations if present, only declarations if available, "
        "otherwise cite the association. Choose confirm.")
MODES = ("engine","alone","hybrid_plain","hybrid_semantic")


def memory():
    total = 0
    for p in psutil.process_iter(["name","memory_info"]):
        if (p.info["name"] or "").lower() in ("ollama.exe","llama-server.exe") and p.info["memory_info"]:
            total += p.info["memory_info"].rss
    return round(total/1048576,1)


def predict(lines, indices, mode, versions):
    start=perf_counter()
    records,docs=[],[]
    for n in indices:
        raw,stamp,_=parse(lines[n-1])
        records.append(SimpleNamespace(id=UUID(int=n), observation=raw,source=raw["source"],observed_at=stamp))
        docs.append(ai.document(str(n),"observations.jsonl",stamp,json.dumps(raw)))
    required=[str(n) for n,r in zip(indices,records) if r.source in ("rdap","inventory")] or list(map(str,indices))
    engine=decide(records,False) if mode!="alone" else None
    label=engine.classification if engine else None
    refs=required
    invoked=mode=="alone" or (mode.startswith("hybrid") and label=="unknown")
    raw_label=guide=None
    metrics={}
    if invoked:
        if mode=="hybrid_semantic":
            guide=ai.rank("ownership "+engine.reason,ai.GUIDES,versions[ai.EMBED],1)[0]
            docs.append(guide)
        task=TASK if not engine else TASK+" Engine: "+engine.reason
        try:
            choice,refs,metrics=ai.choose(task,docs,CLASSES,["confirm"],versions,cached=False)
            raw_label=choice.classification
        except ValueError:
            refs=[]
        if mode=="alone":
            label=raw_label or "unknown"
        elif raw_label!=label or set(refs)!=set(required):
            refs=required
    return dict(prediction=label, proposed=raw_label, citations=refs, expected_sources=required,
                invoked=invoked, guide=guide and guide["id"], tokens=metrics.get("output_tokens"),
                ms=round(1000*(perf_counter()-start),3), rss_mib=memory())


def score(rows, truth):
    matrix={c:{k:0 for k in CLASSES} for c in CLASSES}
    errors=[]
    for case,row in rows.items():
        expected,actual=truth[case],row["prediction"]
        matrix[expected][actual]+=1
        if actual!=expected:
            errors.append(case)
    classes={}
    for c in CLASSES:
        tp=matrix[c][c]
        fp=sum(r[c] for r in matrix.values())-tp
        fn=sum(matrix[c].values())-tp
        classes[c]=dict(precision=tp/max(1,tp+fp), recall=tp/max(1,tp+fn),
                        f1=2*tp/max(1,2*tp+fp+fn),fp=fp,fn=fn)
    n=len(rows)
    assert sum(sum(r.values()) for r in matrix.values())==n==len(truth)
    definite=[k for k,r in rows.items() if r["prediction"]!="unknown"]
    calls=[r for r in rows.values() if r["invoked"]]
    return dict(confusion=matrix,per_class=classes,macro_f1=sum(c["f1"] for c in classes.values())/4,
        incorrect=errors,coverage=len(definite)/n,abstention=(n-len(definite))/n,
        citation_exact=sum(set(r["citations"])==set(r["expected_sources"]) for r in rows.values())/n,
        unsupported_rate=sum(k in errors or set(rows[k]["citations"])!=set(rows[k]["expected_sources"])
                             for k in definite)/len(definite) if definite else None,definitive_count=len(definite),
        invocation_rate=len(calls)/n,median_ms=median(r["ms"] for r in rows.values()),
        invoked_median_ms=median(r["ms"] for r in calls) if calls else None,
        max_sampled_rss_mib=max(r["rss_mib"] for r in rows.values()),rows=rows)


if __name__=="__main__":
    versions=ai.provider.versions()
    lines=DEMO.read_bytes().splitlines()
    cases=json.loads((OUT/"ai-cases.json").read_text())
    results={}
    for mode in MODES:
        results[mode]={k:predict(lines,v,mode,versions) for k,v in cases.items()}
        print(mode,"completed",flush=True)
    docs=[ai.document("11","observations.jsonl","2026-02-01",lines[10].decode())]
    repeats=[ai.choose(TASK,docs,CLASSES,["confirm"],versions)[2] for _ in range(2)]
    truth=json.loads((ROOT/"datasets/ground_truth/ai.json").read_text())
    report=dict(versions=versions,cache_trials=repeats,embedding_cache=ai.vectors.cache_info()._asdict(),
                methods={m:score(rows,truth) for m,rows in results.items()})
    (OUT/"ai-results.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
