"""Prototype policy exclusively for the fictional teaching workspace."""
import json
from pathlib import Path
from math import isfinite

POLICY=json.loads(Path(__file__).with_name("risk_policy.json").read_text())
IMPORTANCE={"Critical":1,"High":.75,"Medium":.5,"Low":.25,"Unknown":None}


def assess(state, severity, epss, kev, exposure, importance, services, policy=POLICY):
    weights=policy["weights"]
    likelihood=1 if kev is True else epss if kev is False else None
    values=dict(Severity=severity/10 if severity is not None else None,
                Likelihood=likelihood,Exposure={"external":1,"internal":.25}.get(exposure),
                Criticality=IMPORTANCE[importance],
                Dependencies=min(1,services/3) if services is not None else None)
    if (set(values)!=set(weights) or sum(weights.values())!=100 or
        any(not isfinite(w) or w<0 for w in weights.values()) or
        any(v is not None and not 0<=v<=1 for v in values.values())):
        raise ValueError("Invalid risk policy or input")
    result=dict(policy=policy,score=None,band="Review required",factors=[],interval=None,
                missing=[k for k,v in values.items() if v is None])
    if state!="Affected":
        if state=="Unaffected":
            result["band"]="Not applicable"
        return result
    low=high=0
    for key,v in values.items():
        weight=weights[key]
        points=None if v is None else round(weight*v,4)
        result["factors"].append(dict(name=key,value=v,weight=weight,points=points))
        if points is None:
            high+=weight
        else:
            low+=points
            high+=points
    result["interval"]=[round(low,2),round(high,2)]
    if not result["missing"]:
        score=round(low,2)
        result.update(score=score,band="Critical" if score>=80 else "High" if score>=60
                      else "Medium" if score>=40 else "Low")
    return result
