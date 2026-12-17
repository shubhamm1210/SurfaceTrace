"""Manual public bibliography refresh. No imports from the database or inventory."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import time

import httpx

from public_advisories import URLS, LIMITS, require, digest, epss, kev, nvd

PACKAGES = (("PyPI","requests"),("PyPI","jinja2"),("PyPI","pillow"),
            ("npm","lodash"),("npm","axios"),("npm","minimist"))
DEST = Path(__file__).resolve().parents[1]/"datasets/reference/catalogue.local.json"
OSV = "https://api.osv.dev/v1/query"
IDENTIFIER = re.compile(r"CVE-20[0-9]{2}-[0-9]{4,10}")
GHSA = re.compile(r"GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}")


def now():
    return datetime.now(timezone.utc).isoformat()


def retrieve(client, source, last, package=None, ids=()):
    require(source in ("osv","nvd","epss","kev"))
    require((len(ids)<=20 or source=="kev") and all(IDENTIFIER.fullmatch(i) for i in ids))
    url = {"osv":OSV, "kev":URLS["kev"],
           "nvd":"https://services.nvd.nist.gov/rest/json/cves/2.0?cveIds="+",".join(ids),
           "epss":"https://api.first.org/data/v1/epss?cve="+",".join(ids)}[source]
    options = {}
    if source=="osv":
        require(package in PACKAGES)
        options["json"]={"package":{"ecosystem":package[0],"name":package[1]}}
    for attempt in range(2):
        if source in last:
            time.sleep(max(0,LIMITS[source]-(time.monotonic()-last[source])))
        last[source]=time.monotonic()
        try:
            with client.stream("POST" if options else "GET",url,**options) as res:
                res.raise_for_status()
                raw=bytearray()
                for chunk in res.iter_bytes(32768):
                    raw.extend(chunk)
                    require(len(raw)<=5000000)
            return json.loads(raw),dict(url=url,retrieved=now(),sha256=sha256(raw).hexdigest(),
                                        size=len(raw),status="ok")
        except httpx.HTTPError:
            if attempt:
                raise


def select_records(data, package):
    ecosystem,name=package
    selected={}
    for entry in data.get("vulns",[]):
        if entry.get("withdrawn") or not GHSA.fullmatch(entry["id"]):
            continue
        aliases = [v for v in entry.get("aliases",[]) if IDENTIFIER.fullmatch(v)]
        if len(aliases)!=1 or int(aliases[0][4:8])>2024:
            continue
        matches = [a for a in entry["affected"] if a["package"]["ecosystem"]==ecosystem
                   and a["package"]["name"].lower()==name]
        if len(matches)!=1:
            continue
        affected,=matches
        purl = "pkg:"+ecosystem.lower()+"/"+name
        if affected["package"].get("purl",purl)!=purl:
            continue
        ranges = [r for r in affected.get("ranges",[]) if r.get("type") in ("ECOSYSTEM","SEMVER")]
        if not ranges or not all(isinstance(r["events"],list) for r in ranges):
            continue
        selected[aliases[0]]=dict(id=aliases[0],alias=entry["id"],purl=purl,
            modified=entry["modified"],ranges=ranges,source="osv:"+name)
    return sorted(selected.values(),key=lambda v:v["id"])[:4]


def sync():
    records, log, last = {}, {}, {}
    with httpx.Client(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(15,connect=6)) as client:
        def request(provider,key,**kw):
            try:
                data,log[key]=retrieve(client,provider,last,**kw)
                return data
            except (httpx.HTTPError,ValueError,TypeError,KeyError,RecursionError) as exc:
                log[key]=dict(status=type(exc).__name__,retrieved=now())
                print(key,log[key]["status"],getattr(getattr(exc,"response",None),"status_code",""),flush=True)
                return None

        for package in PACKAGES:
            key="osv:"+package[1]
            data=request("osv",key,package=package)
            if not data:
                continue
            for item in select_records(data,package):
                records.setdefault(item["id"],item)
            print(key,len(records),flush=True)
        ids=sorted(records)
        if not ids:
            raise SystemExit("No verified records. Prior snapshot retained.")
        for start in range(0,len(ids),20):
            batch=ids[start:start+20]
            for provider in ("nvd","epss"):
                key=provider+str(start)
                data=request(provider,key,ids=batch)
                if not data:
                    continue
                rows=data.get("vulnerabilities" if provider=="nvd" else "data",[])
                for row in rows:
                    identifier=row["cve"]["id"] if provider=="nvd" else row["cve"]
                    if identifier not in batch:
                        continue
                    records[identifier][provider]=(nvd({"vulnerabilities":[row]},identifier)
                        if provider=="nvd" else epss({"data":[row],"status":data["status"]},identifier))
                    records[identifier][provider+"_source"]=key
        data=request("kev","kev")
        if data:
            for identifier in ids:
                records[identifier]["kev"]=kev(data,identifier)
    result=dict(records=list(records.values()),sources=log,created=now())
    result["checksum"]=digest(result)
    temp=DEST.with_suffix(".tmp")
    temp.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    temp.replace(DEST)
    print("Unique records",len(records),{k:sum(k in r for r in records.values()) for k in ("nvd","epss","kev")})


if __name__=="__main__":
    sync()
