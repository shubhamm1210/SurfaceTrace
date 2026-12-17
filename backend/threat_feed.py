"""Manual, fixed public metadata requests only. No database or asset access."""
from copy import deepcopy

import httpx

from catalogue_sync import PACKAGES, retrieve, now
from component_lab import catalogue
from public_advisories import ALIAS, CVE, epss, kev, nvd, require


def baseline():
    data=catalogue()
    for r in data["records"]:
        r["as_of"]={p:data["sources"][key] for p,key in
                    (("osv",r["source"]),("epss",r["epss_source"]),("nvd",r["nvd_source"]),("kev","kev"))}
    return dict(data,series="public-v1",origin="Pinned catalogue")


def enrich(data,provider,ids):
    if provider=="kev":
        return {key:kev(data,key) for key in ids}
    rows=data["data" if provider=="epss" else "vulnerabilities"]
    result={}
    for row in rows:
        key=row["cve"] if provider=="epss" else row["cve"]["id"]
        require(key in ids and key not in result)
        result[key]=(epss(dict(data=[row],status=data["status"]),key) if provider=="epss"
                     else nvd(dict(vulnerabilities=[row]),key))
    return result


def osv_fields(data,expected):
    out={}
    for row in data.get("vulns",[]):
        if row["id"] not in expected:
            continue
        key,purl=expected[row["id"]]
        require(key in row.get("aliases",[]))
        affected=[a for a in row.get("affected",[]) if a["package"].get("purl")==purl]
        if not affected and not row.get("withdrawn"):
            continue
        values=dict(modified=row["modified"],withdrawn=row.get("withdrawn"),
            fixes=sorted({r["url"] for r in row.get("references",[]) if r.get("type")=="FIX"
                          and isinstance(r.get("url"),str) and r["url"].startswith("https://")})[:10])
        if affected:
            values["ranges"]=[r for a in affected for r in a.get("ranges",[]) if r["type"] in ("ECOSYSTEM","SEMVER")]
            require(all(isinstance(r.get("events"),list) and
                        all(isinstance(event,dict) and all(isinstance(v,str) for v in event.values())
                            for event in r["events"]) for r in values["ranges"]))
        require(isinstance(values["modified"],str))
        out[key]=values
    return out


def collect(previous):
    records={r["id"]:deepcopy(r) for r in previous["records"]}
    approved=baseline()["records"]+[dict(id=CVE,alias=ALIAS,purl="pkg:pypi/requests",source="osv:requests")]
    log,last={},{}
    with httpx.Client(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(15,connect=5)) as client:
        def fetch(provider,label,ids,package=None):
            try:
                data,meta=retrieve(client,provider,last,package=package,ids=() if package else ids)
                if package:
                    rows=osv_fields(data,{r["alias"]:(r["id"],r["purl"]) for r in approved if r["id"] in ids})
                else:
                    rows=enrich(data,provider,ids)
                missing=sorted(set(ids)-rows.keys())
                if missing:
                    meta.update(status="partial",missing=missing)
                log[label]=meta
                for key,fields in rows.items():
                    if key not in records:
                        record=next(r for r in approved if r["id"]==key)
                        records[key]=dict(record,as_of={})
                    record=records[key]
                    if package:
                        record.update(fields)
                    else:
                        record[provider]=fields
                    record["as_of"][provider]=meta
            except (ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError,httpx.HTTPError) as exc:
                log[label]=dict(status=type(exc).__name__,retrieved=now())
        for package in PACKAGES:
            label="osv:"+package[1]
            ids=[r["id"] for r in approved if r["source"]==label]
            if ids:
                fetch("osv",label,ids,package)
        ids=sorted(r["id"] for r in approved if r["id"] in records)
        for i in range(0,len(ids),20):
            for provider in ("nvd","epss"):
                fetch(provider,provider+str(i),ids[i:i+20])
        fetch("kev","kev",ids)
    return dict(series="public-v1",origin="Manual sync",created=now(),records=list(records.values()),sources=log)
