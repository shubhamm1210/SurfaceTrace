"""Compare normalized observations. Absence is an evidence gap only."""
from datetime import datetime,timedelta


def observation(value,source,stamp):
    return dict(value=value,source=source,observed=stamp)


def compare(old,new,origin,initial=False):
    events=[]
    for key in sorted(old.keys()|new.keys()):
        prior,current=old.get(key),new.get(key)
        kind,entity=key.split(":",1)
        if initial and kind!="Stale":
            continue
        if prior and current and prior["value"]==current["value"]:
            continue
        if not current:
            if kind=="Stale":
                continue
            kind="Missing observation"
        elif kind=="Asset" and not prior:
            kind="New asset"
        uncertain=kind in ("Stale","Missing observation")
        source=(current or prior)["source"]
        public=kind in ("Advisory","EPSS","KEV")
        relevant=kind not in ("Website","Infrastructure") or uncertain
        events.append(dict(kind=kind,entity=entity,previous=prior,current=current,
            source=source,origin="Public intelligence" if public and origin!="Controlled replay" else origin,
            uncertainty="Verify freshness. No removal or remediation inferred." if uncertain else
                        "Observation only. No conclusion about compromise.",
            relevant=relevant))
    return events


def mark_stale(rows,now):
    for key,row in list(rows.items()):
        if key.startswith(("Website:","Component:","API:","Infrastructure:")) and row["observed"]:
            if now-datetime.fromisoformat(row["observed"])>timedelta(days=180):
                rows["Stale:"+key]=observation("Over 180 days",row["source"],row["observed"])


def replay():
    values=[
        ("Asset:portal.violet.example",{"tracked":False},{"tracked":True}),
        ("Asset:new.violet.example",None,{"tracked":False}),
        ("Environment:portal.violet.example","unknown","uat"),
        ("API:accounts","Documented only","Matched"),
        ("Component:demo-lib","1.0","1.1"),
        ("Applicability:demo-lib","Insufficient evidence","Unaffected"),
        ("Advisory:DEMO-1","Original","Corrected"),
        ("EPSS:DEMO-1",0.01,0.02),("KEV:DEMO-1",False,True),
        ("Dependency:checkout","Unknown","Confirmed"),
        ("Priority:demo-lib","Review required","Not applicable"),
        ("Website:archive.violet.example","internal",None),
        ("Infrastructure:mirror","Shared","Dedicated"),
        ("Component:unchanged","2.0","2.0")]
    old,new={},{}
    for key,a,b in values:
        if a is not None:
            old[key]=observation(a,"Synthetic fixture · "+key,"2026-06-01T00:00:00+00:00")
        if b is not None:
            new[key]=observation(b,"Synthetic fixture · "+key,"2026-11-30T00:00:00+00:00")
    new["Component:unchanged"]=old["Component:unchanged"]
    mark_stale(new,datetime.fromisoformat("2026-12-01T00:00:00+00:00"))
    return old,new
