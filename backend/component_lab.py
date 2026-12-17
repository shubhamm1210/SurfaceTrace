"""Finite course data only. No target, user inventory, feed or path parameters."""
from hashlib import sha256
import json
import re

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from observations import ROOT
from public_advisories import digest, require

PIN = "5a2a6770f673424be2b960dce99446bc6550ae445283a6dc6cd87679591d1e5a"
INPUTS = {
    "demo": ("datasets/synthetic/components.jsonl",
             "454661cd66e12a75df3921a3cbf78d49f22401f77b966fca8f6d771934befae1"),
    "benchmark": ("evaluation/components.jsonl",
                  "d81dc933cb6de525bad0bf87245e3a47257cbeb43c92e074a425f9386ac8d00d"),
}


def catalogue():
    data = json.loads((ROOT/"datasets/reference/catalogue-3b.json").read_text(encoding="utf8"))
    require(data.pop("checksum") == digest(data) == PIN)
    seen = set()
    for record in data["records"]:
        require(not seen.intersection((record["id"],record["alias"])))
        seen.update((record["id"],record["alias"]))
    return data


def inputs(mode):
    filename, expected = INPUTS[mode]
    content = (ROOT/filename).read_bytes().replace(b"\r\n",b"\n")
    require(sha256(content).hexdigest() == expected)
    return [json.loads(line) for line in content.splitlines()]


def parse_component(row):
    require(row["synthetic"] is True and row["host"].endswith(".example"))
    data, kind = row["data"], row["source"]
    purl = distribution = None
    gaps = []
    if kind=="cyclonedx":
        require(data["bomFormat"]=="CycloneDX" and data["specVersion"]=="1.5")
        component, = data["components"]
        name, version, purl = component["name"], component.get("version"), component["purl"]
        require(component["type"]=="library" and purl.split("/")[-1]==name)
    elif kind=="python":
        req = Requirement(data["requirement"])
        require(not (req.url or req.extras or req.marker))
        name = canonicalize_name(req.name)
        specs=list(req.specifier)
        require(not specs or (len(specs)==1 and specs[0].operator=="=="))
        version = specs[0].version if specs else None
        purl = "pkg:pypi/"+name
    elif kind=="npm":
        (name, item), = data["dependencies"].items()
        require(re.fullmatch("[a-z0-9.-]+",name))
        purl, version = "pkg:npm/"+name, item.get("version")
    elif kind=="container":
        item, = data["packages"]
        purl, version = item["purl"], item.get("version")
        name = purl.split("/")[-1]
    elif kind=="os":
        name, version, distribution = data["package"], data["revision"], data["distribution"]
        require(distribution=="Debian demo")
        purl = "pkg:deb/debian/"+name
        gaps.append("No authoritative distribution or backport mapping")
    elif kind=="http":
        name,version = data["headers"]["Server"],None
        gaps.append("Unverified HTTP label. Package identity unknown")
    else:
        raise ValueError("Unknown exercise format")
    if purl:
        require(re.fullmatch(r"pkg:(?:pypi|npm|deb/debian)/[a-z0-9.-]+",purl))
    if not version:
        gaps.append("No exact version declaration")
    conflict = bool(row.get("otherVersion") and row["otherVersion"]!=version)
    if conflict:
        gaps.append("Disagreeing version declarations")
    return dict(product=name if purl else "Unknown", label=name, vendor=None, purl=purl,
                version=version, distribution=distribution, gaps=gaps,
                verification="Conflicting" if conflict else "Declared" if version else "Unknown",
                confidence="Limited" if gaps else "Explicit",
                category={"http":"Metadata","os":"OS package"}.get(kind,"Library"))


def release(number, ecosystem):
    if ecosystem=="npm":
        if number=="0":
            return (0,0,0)
        require(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}",number))
        return tuple(map(int,number.split(".")))
    require(ecosystem=="pypi")
    value = Version(number)
    require(not (value.local or value.epoch or value.is_prerelease or value.is_postrelease))
    return value


def in_interval(version, lower, upper):
    require(lower < upper)
    return lower <= version < upper


def exercise(mode, naive=False):
    # Only the two hash-pinned datasets and reviewed historical snapshot enter this loop.
    rows, records = inputs(mode), catalogue()["records"]
    components, results = {}, {}
    for row in rows:
        tech = parse_component(row)
        components[row["id"]] = (row,tech)
        for record in records:
            key=row["id"],record["id"]
            if naive:
                if record["purl"].split("/")[-1] in tech["label"].lower():
                    results[key]={"state":"Affected","reason":"Package name substring only"}
                continue
            if tech["purl"] != record["purl"]:
                continue
            decision = dict(state="Insufficient evidence",matched=[tech["purl"]],
                missing=[],conflicts=[],fixed=None,method="Historical OSV package exercise",
                remediation="Review the linked OSV record and confirm a supported release with the maintainer.",
                reason="The package matches but the release cannot be verified.")
            results[key]=decision
            if tech["verification"]=="Conflicting":
                decision["conflicts"]=[tech["version"],row["otherVersion"]]
                continue
            if tech["gaps"]:
                decision["missing"]=tech["gaps"]
                continue
            if record.get("nvd",{}).get("status","").lower() in ("rejected","withdrawn"):
                decision["missing"]=["Active advisory"]
                continue
            ecosystem = tech["purl"].split("/")[0][4:]
            try:
                interval,=record["ranges"]
                require(interval["type"]=={"pypi":"ECOSYSTEM","npm":"SEMVER"}[ecosystem])
                start,end=interval["events"]
                require(set(start)=={"introduced"} and set(end)=={"fixed"})
                low,high=(release(v,ecosystem) for v in (start["introduced"],end["fixed"]))
                require(low<high)
                v=release(tech["version"],ecosystem)
            except (KeyError,ValueError,TypeError):
                decision["missing"]=["Supported release and single interval"]
                continue
            decision["fixed"]=end["fixed"]
            decision["matched"].append("OSV release interval · inclusive introduction, exclusive fix")
            if not in_interval(v,low,high):
                decision.update(state="Unaffected",reason="Outside the recorded upstream package interval.")
            elif row.get("deployment")=="unconfirmed":
                decision.update(state="Potentially affected",missing=["Deployment confirmation"],
                                reason="The release matches but deployment is unconfirmed.")
            else:
                decision.update(state="Affected",reason="The synthetic release falls within the upstream package interval. Runtime applicability is unverified.")
    return components, results
