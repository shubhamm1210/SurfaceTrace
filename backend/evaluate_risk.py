"""Synthetic continuity exercise. No asset inputs or network access."""
from math import log2
from itertools import combinations
import json
from observations import ROOT
from risk_policy import assess,POLICY


def metrics(scores,expected):
    order=sorted(scores,key=lambda k:-scores[k])
    gain={k:len(expected)-i for i,k in enumerate(expected)}
    def dcg(keys):
        return sum((2**gain[k]-1)/log2(i+2) for i,k in enumerate(keys))
    errors=[[a,b] for a,b in combinations(expected,2) if scores[a]<=scores[b]]
    return dict(order=order,ndcg=dcg(order)/dcg(expected),
                pair_accuracy=1-len(errors)/(len(order)*(len(order)-1)/2),disagreements=errors,scores=scores)


def run():
    cases=json.loads((ROOT/"evaluation/risk-cases.json").read_text())
    alternate=dict(version="sensitivity",weights=dict(POLICY["weights"],Severity=35,Criticality=10))
    outputs={}
    for split in ("development","held"):
        rows=cases[split]
        outputs[split]=dict(severity={k:v[0] for k,v in rows.items()})
        for key,policy in (("context",POLICY),("sensitivity",alternate)):
            outputs[split][key]={k:assess("Affected",*v,policy)["score"] for k,v in rows.items()}
    truth=json.loads((ROOT/"datasets/ground_truth/risk.json").read_text())
    result={s:{k:metrics(v,truth[s]) for k,v in methods.items()} for s,methods in outputs.items()}
    def score(e=.1,k=False,x="external",b="High",n=1):
        return assess("Affected",7,e,k,x,b,n)
    controls={}
    for key,state in cases["controls"].items():
        r=score(x=state) if key=="unknown_exposure" else score(b=state) if key=="unknown_business" else assess(state,7,.1,False,"external","High",1)
        controls[key]=dict(score=r["score"],interval=r["interval"],band=r["band"])
        assert r["score"] is None
    result.update(controls=controls,checks={
        "epss":score()["score"]<score(.5)["score"],
        "kev":score()["score"]<score(k=True)["score"]==score(.9,True)["score"],
        "shared":score(n=3)["score"]>score()["score"],
        "reproducible":all(assess("Affected",*v)["score"]==outputs[s]["context"][k]
                           for s in outputs for k,v in cases[s].items())})
    assert all(result["checks"].values())
    return result


if __name__=="__main__":
    result=run()
    (ROOT/"evaluation/risk-results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    for split in ("development","held"):
        for k,r in result[split].items():
            print(split,k,r["ndcg"],r["pair_accuracy"],r["disagreements"])
