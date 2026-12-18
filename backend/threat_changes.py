"""Compare public metadata or a separately labelled fictional replay."""
import json

from component_lab import exercise, package_decision
from observations import ROOT
from public_advisories import digest, require
from supply import build

PIN="2c62de525c5615c1220740df4468fe1d04a240b77e21fae152379b30bf01c49c"


def captured():
    data=json.loads((ROOT/"datasets/reference/threat-6.json").read_text(encoding="utf8"))
    for row in data["records"]:
        row["as_of"]={p:data["sources"][key] for p,key in row["as_of"].items()}
    require(digest(data)==PIN)
    return data


def fields(row):
    nvd=row.get("nvd",{})
    return {"Affected versions":("osv",row["ranges"]),
            "CVSS":("nvd",nvd.get("cvss")),
            "EPSS":("epss",row.get("epss",{}).get("probability")),
            "KEV":("kev",row.get("kev",{}).get("listed")),
            "Withdrawal":("osv",row.get("withdrawn")),
            "Status correction":("nvd",nvd.get("status")),
            "Remediation":("osv",row.get("fixes"))}


def changes(before,after, *, components, graph):
    prior={r["id"]:r for r in before["records"]}
    services={n["id"]:n["label"] for n in graph["nodes"] if n["kind"]=="Service"}
    events=[]
    old_hash,new_hash=digest(before),digest(after)
    for row in after["records"]:
        key=row["id"]
        old=prior.get(key)
        updates=[]
        if not old:
            updates.append(("Added to catalogue","osv",None,row["alias"]))
        else:
            for category,(provider,value) in fields(row).items():
                previous=fields(old)[category][1]
                if category=="Remediation" and previous is None:
                    continue  # The older schema did not capture reference lists.
                if provider not in row["as_of"] or previous==value:
                    continue
                if category=="Status correction" and value in ("Rejected","Withdrawn"):
                    category="Withdrawal"
                updates.append((category,provider,previous,value))
        if not updates:
            continue
        matches=[]
        for cid,(original,tech) in components.items():
            if tech["purl"]!=row["purl"]:
                continue
            current=package_decision(original,tech,row)
            previous=package_decision(original,tech,old)["state"] if old else None
            paths=[dict(service=services[p["root"]],path=p["path"],gaps=p["gaps"])
                   for p in graph["dependencies"] if p["root"] in services and p["target"]==cid]
            matches.append(dict(component=cid,observation=original,previous=previous,
                                decision=current,paths=paths))
        for category,provider,previous,value in updates:
            source=row["as_of"][provider]
            relevant=any(m["decision"]["state"]!="Unaffected" or m["previous"] not in
                         (None,"Unaffected") for m in matches)
            event=dict(advisory=key,category=category,provider=provider,previous=previous,
                       current=value,source=source,prior_source=old["as_of"].get(provider) if old else None,
                       inventory=matches,relevant=relevant,origin=after["origin"],
                       before=old_hash,after=new_hash)
            event["fingerprint"]=digest([old_hash,new_hash,key,category,provider,previous,value])
            events.append(event)
    return events


def demonstration_changes(before, after):
    components, _ = exercise("demo")
    return changes(before, after, components=components, graph=build("demo"))


def replay():
    before=captured()
    before.update(origin="Controlled replay",series="replay-v1")
    before["records"]=[r for r in before["records"] if r["id"]!="CVE-2024-35195"]
    after=captured()
    after.update(origin="Controlled replay",series="replay-v1")
    rows={r["id"]:r for r in after["records"]}
    rows["CVE-2016-10745"]["nvd"]["cvss"]={"score":4.2,"severity":"Synthetic"}
    rows["CVE-2019-10906"]["ranges"]=[dict(type="ECOSYSTEM",events=[{"introduced":"0"},{"fixed":"2.8.0"}])]
    rows["CVE-2020-28168"]["epss"]["probability"]=0.12345
    kev=rows["CVE-2021-3749"]["kev"]
    kev["listed"]=not kev["listed"]
    rows["CVE-2014-1932"]["withdrawn"]="Synthetic withdrawal"
    rows["CVE-2018-16487"]["fixes"]=["Synthetic correction bulletin"]
    rows["CVE-2019-10742"]["nvd"]["status"]="Synthetic correction"
    for data in (before,after):
        data["sources"]={}
        for r in data["records"]:
            r["as_of"]={k:dict(status="Synthetic",retrieved=data["created"],
                sha256=digest([k,r["id"],fields(r)])) for k in r["as_of"]}
    return before,after
