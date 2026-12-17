"""Explicit public-data sync. This module has no access to the application database."""
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time

import httpx
from pydantic import BaseModel, ConfigDict, AwareDatetime, Field, HttpUrl

CVE = "CVE-2024-35195"
ALIAS = "GHSA-9wx4-h78v-vm56"
SUPPLIER = "https://github.com/psf/requests/security/advisories/" + ALIAS
URLS = {
    "nvd": "https://services.nvd.nist.gov/rest/json/cves/2.0?cveId=" + CVE,
    "osv": "https://api.osv.dev/v1/vulns/" + ALIAS,
    "epss": "https://api.first.org/data/v1/epss?cve=" + CVE,
    "kev": "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
    "cpe": "https://services.nvd.nist.gov/rest/json/cpes/2.0?keywordSearch=python%20requests&resultsPerPage=100",
}
CACHE = Path(__file__).resolve().parents[1] / "datasets/reference/public-advisories.json"
LIVE = CACHE.with_name("public-advisories.local.json")
LIMITS = {"nvd": 7, "cpe": 7, "osv": 1, "epss": 2, "kev": 3}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def require(condition):
    if not condition:
        raise ValueError("Unexpected provider data")


def nvd(data, identifier=CVE):
    row, = data["vulnerabilities"]
    cve = row["cve"]
    require(cve["id"] == identifier and isinstance(cve["vulnStatus"], str))
    metric = next((r for kind in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30")
                   for r in cve.get("metrics", {}).get(kind, [])), None)
    cvss = None
    if metric:
        values = metric["cvssData"]
        require(0 <= values["baseScore"] <= 10 and values["vectorString"].startswith("CVSS:"))
        cvss = dict(score=values["baseScore"], severity=values["baseSeverity"],
                    version=values["version"], vector=values["vectorString"], source=metric["source"])
    return dict(id=identifier, status=cve["vulnStatus"], cvss=cvss,
                has_configuration=bool(cve.get("configurations")), modified=cve["lastModified"])


def osv(data):
    require(data["id"] == ALIAS and CVE in data["aliases"])
    require([v for v in data["aliases"] if v.startswith("CVE-")] == [CVE])
    package, = [r for r in data["affected"] if r["package"].get("purl") == "pkg:pypi/requests"]
    require(package["package"]["ecosystem"] == "PyPI")
    require(isinstance(package["ranges"], list))
    return dict(id=ALIAS, aliases=[CVE], withdrawn=data.get("withdrawn"),
                purl=package["package"]["purl"], ranges=package["ranges"], modified=data["modified"],
                supplier=SUPPLIER if any(r["url"] == SUPPLIER for r in data["references"]) else None)


def epss(data, identifier=CVE):
    row, = data["data"]
    require(data["status"] == "OK" and row["cve"] == identifier)
    p, q = float(row["epss"]), float(row["percentile"])
    require(0 <= p <= 1 and 0 <= q <= 1)
    return dict(probability=p, percentile=q, date=date.fromisoformat(row["date"]).isoformat())


def kev(data, identifier=CVE):
    rows = data["vulnerabilities"]
    require(len(rows) == data["count"] > 0 and all(isinstance(r["cveID"], str) for r in rows))
    match = next((r for r in rows if r["cveID"] == identifier), None)
    return dict(listed=bool(match), released=datetime.fromisoformat(data["dateReleased"]).isoformat(),
                added=match["dateAdded"] if match else None, catalogue=data["catalogVersion"])


def cpe(data):
    examples = []
    for row in data["products"]:
        name = row["cpe"]["cpeName"]
        require(name.startswith("cpe:2.3:") and isinstance(row["cpe"]["deprecated"], bool))
        if name.startswith("cpe:2.3:a:python-requests:requests:"):
            examples.append(dict(name=name, deprecated=row["cpe"]["deprecated"]))
    return dict(total=data["totalResults"], examples=examples[:2])


ADAPTERS = dict(nvd=nvd, osv=osv, epss=epss, kev=kev, cpe=cpe)


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: HttpUrl
    retrieved: AwareDatetime
    bytes: int = Field(gt=0, le=5000000)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    data: dict
    checksum: str


def validate(snapshot):
    require(isinstance(snapshot,dict) and isinstance(snapshot["errors"],dict))
    require(datetime.fromisoformat(snapshot["attempted"]).tzinfo is not None)
    require(set(snapshot["sources"]) <= URLS.keys())
    for key, row in snapshot["sources"].items():
        source = Source.model_validate(row)
        require(row["url"] == URLS[key] and source.checksum == digest(source.data))
        d = source.data
        if key == "osv":
            require(d["id"] == ALIAS and d["aliases"] == [CVE] and d["supplier"] in (None,SUPPLIER))
            require(isinstance(d["ranges"],list) and all(
                isinstance(r,dict) and isinstance(r.get("events"),list) and
                all(isinstance(e,dict) for e in r["events"]) for r in d["ranges"]))
        elif key == "nvd":
            require(d["id"] == CVE and isinstance(d["status"],str) and type(d["has_configuration"]) is bool)
            if d["cvss"] is not None:
                require(0 <= d["cvss"]["score"] <= 10 and d["cvss"]["vector"].startswith("CVSS:"))
        elif key == "epss":
            require(0 <= d["probability"] <= 1 and 0 <= d["percentile"] <= 1)
            date.fromisoformat(d["date"])
        elif key == "kev":
            require(type(d["listed"]) is bool and isinstance(d["catalogue"],str))
            datetime.fromisoformat(d["released"])
    return snapshot


def read_cache(path=CACHE):
    require(path.stat().st_size < 100000)
    return validate(json.loads(path.read_text(encoding="utf-8")))


def fetch(client, key):
    with client.stream("GET", URLS[key]) as response:
        response.raise_for_status()
        require(response.status_code == 200)
        raw = bytearray()
        for chunk in response.iter_bytes(32768):
            raw.extend(chunk)
            require(len(raw) <= 5000000)
    data = ADAPTERS[key](json.loads(raw))
    return dict(url=URLS[key], retrieved=datetime.now(timezone.utc).isoformat(),
                bytes=len(raw), sha256=sha256(raw).hexdigest(), data=data, checksum=digest(data))


def sync(path=LIVE, transport=None, sleep=time.sleep):
    sources = read_cache(path)["sources"] if path.exists() else (
        read_cache()["sources"] if path == LIVE and CACHE.exists() else {})
    errors = {}
    last = {}
    with httpx.Client(timeout=httpx.Timeout(12, connect=6), trust_env=False,
                      follow_redirects=False, transport=transport) as client:
        for key in URLS:
            group = "nvd" if key == "cpe" else key
            for attempt in range(2):
                if group in last:
                    sleep(max(0, LIMITS[key] - (time.monotonic()-last[group])))
                last[group] = time.monotonic()
                try:
                    candidate = fetch(client, key)
                    validate(dict(sources={key:candidate}, errors={}, attempted=candidate["retrieved"]))
                    sources[key] = candidate
                    errors.pop(key, None)
                    break
                except (httpx.HTTPError, KeyError, ValueError, IndexError, TypeError,
                        AttributeError, RecursionError, OverflowError) as exc:
                    errors[key] = type(exc).__name__
                    if not isinstance(exc, httpx.HTTPError):
                        break
    result = validate(dict(sources=sources, errors=errors, attempted=datetime.now(timezone.utc).isoformat()))
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    temp.replace(path)
    return result


if __name__ == "__main__":
    result = sync()
    print("Cached providers", sorted(result["sources"]), "Failures", result["errors"])
