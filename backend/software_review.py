"""Review one explicitly assigned remediation exercise. No target or feed search."""
from typing import Literal
import json

from packaging.version import Version, InvalidVersion
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from public_advisories import ALIAS, CVE, SUPPLIER

# Keys are exact declarations in the teaching format, not banner signatures.
PRODUCTS = {
    "requests": ("Requests", "Python Software Foundation", "Library", "pkg:pypi/requests"),
    "requests-toolbelt": ("Requests Toolbelt", "Toolbelt contributors", "Library", "pkg:pypi/requests-toolbelt"),
    "nginx": ("NGINX", "F5", "Server", None),
    "django": ("Django", "Django Software Foundation", "Framework", "pkg:pypi/django"),
    "wordpress": ("WordPress", "WordPress contributors", "CMS", None),
    "nodejs": ("Node.js", "OpenJS Foundation", "Runtime", None),
    "postgresql": ("PostgreSQL", "PostgreSQL Global Development Group", "Database", None),
    "debian": ("Debian", "Debian Project", "Operating system", None),
    "python3-requests": ("Requests", "Debian Project", "Library", "pkg:deb/debian/python3-requests"),
    "demo-cloud": ("Demo Cloud", "Fictional provider", "Cloud", None),
}
FIELDS = {"http":"server", "framework":"framework", "application":"application",
          "manifest":"dependency", "package":"package", "os":"distribution",
          "image":"runtime", "database":"engine", "cloud":"service"}


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    host: str = Field(pattern=r"^[a-z0-9.-]{1,80}\.example$")
    synthetic: Literal[True]
    at: AwareDatetime
    source: str
    declaration: dict[str,str]
    version: str | None = Field(None, max_length=60, pattern=r"^[a-zA-Z0-9.+:~_-]+$")
    review: Literal["CVE-2024-35195","GHSA-9wx4-h78v-vm56"] | None = None
    distribution: Literal["Debian demo"] | None = None
    prerequisite: bool | None = None
    supplier_statement: Literal["fixed","affected"] | None = None


def parse_row(line):
    if len(line)>1800:
        raise ValueError
    row = Row.model_validate_json(line)
    if (json.loads(line)["synthetic"] is not True or row.source not in FIELDS
            or list(row.declaration) != [FIELDS[row.source]]):
        raise ValueError
    value = next(iter(row.declaration.values()))
    if not value.isascii() or not value.isprintable() or len(value)>60:
        raise ValueError
    key = value.strip().lower().replace("_","-")
    product, vendor, kind, purl = PRODUCTS.get(key, ("Unknown", None, "Unknown", None))
    exact = row.version is not None and row.source in {"manifest","package","image","os","database"}
    if exact and purl and purl.startswith("pkg:pypi/"):
        try:
            Version(row.version)
        except InvalidVersion:
            exact = False
    return row, dict(key=key if key in PRODUCTS else None, product=product, vendor=vendor,
                     category=kind, purl=purl, version=row.version,
                     verification="Declared" if exact else "Unverified" if row.version else "Unknown",
                     distribution=row.distribution, confidence="Explicit" if exact and product!="Unknown"
                     else "Limited", gaps=([] if exact else ["No verified inventory version"])
                     + (["Unmapped declaration"] if product=="Unknown" else []))


def assigned(row, tech, sources):
    # Only the curated teaching case can enter review. No generic CVE matcher.
    if not row.review or tech["key"] not in ("requests","python3-requests"):
        return False
    return row.review == CVE or CVE in sources.get("osv",{}).get("data",{}).get("aliases",[])


def review(records, sources):
    observed = {t["version"] for r,t in records if t["version"]}
    flags = {r.prerequisite for r,t in records if r.prerequisite is not None}
    statements = {r.supplier_statement for r,t in records if r.supplier_statement}
    row, tech = records[0]
    matched = ["Explicit exercise assignment", tech["purl"]]
    missing, conflicts = [], []
    nvd = sources.get("nvd",{}).get("data",{})
    osv = sources.get("osv",{}).get("data",{})
    fixed = None

    def result(state, reason):
        return dict(state=state, reason=reason, matched=matched, missing=missing,
                    conflicts=conflicts, method="Fixed teaching case · declaration review",
                    remediation=("Consult the supplier advisory and confirm the deployed fix. "
                                 "Use the distribution maintainer's guidance for repackaged builds.")
                    if osv.get("supplier")==SUPPLIER else "Obtain current supplier guidance.",
                    fixed=fixed)

    if len(observed)>1:
        conflicts.append("Multiple versions: "+", ".join(sorted(observed)))
    if len(flags)>1 or len(statements)>1:
        conflicts.append("Conflicting exercise attestations")
    if conflicts:
        return result("Insufficient evidence","Resolve conflicting observations before review.")
    if (nvd.get("id")!=CVE or nvd.get("status","").lower() in ("rejected","withdrawn")
            or osv.get("withdrawn") or osv.get("id")!=ALIAS or osv.get("aliases")!=[CVE]
            or osv.get("purl")!="pkg:pypi/requests"):
        missing.append("Current, consistent public records")
        return result("Insufficient evidence","The assigned advisory could not be verified.")
    if nvd.get("has_configuration"):
        missing.append("Manual review of NVD configuration tree")
        return result("Insufficient evidence","Complex applicability expressions are not evaluated.")
    if not observed or not any(t["verification"]=="Declared" for r,t in records):
        missing.append("Supported, explicitly inventoried version")
        return result("Insufficient evidence","The product declaration alone cannot establish applicability.")
    if tech["key"]=="python3-requests" or any(r.distribution for r,t in records):
        missing.append("Authoritative distribution revision and backport evidence")
        return result("Insufficient evidence","Upstream ordering cannot resolve distribution patches.")
    if len(osv.get("ranges",[]))!=1 or osv["ranges"][0].get("type")!="ECOSYSTEM":
        missing.append("Supported OSV range")
        return result("Insufficient evidence","Unrecognised range structure.")
    events = osv["ranges"][0].get("events",[])
    if len(events)!=2 or events[0]!={"introduced":"0"} or set(events[1])!={"fixed"}:
        missing.append("Reviewed OSV event shape")
        return result("Insufficient evidence","Unsupported boundaries require manual review.")
    try:
        version = Version(next(iter(observed)))
        boundary = Version(events[1]["fixed"])
    except (InvalidVersion, TypeError):
        missing.append("Supported PEP 440 release")
        return result("Insufficient evidence","Unsupported release syntax.")
    fixed = str(boundary)
    if version.is_prerelease or version.local or version.epoch or version.is_postrelease:
        missing.append("Standard public release")
        return result("Insufficient evidence","Build-specific evidence is required.")
    matched.append("OSV PyPI release comparison")
    if statements and (("affected" in statements) != (version < boundary)):
        conflicts.append("Exercise statement differs from the published package range")
        return result("Insufficient evidence","Resolve the supplier statement before review.")
    if version >= boundary:
        return result("Unaffected","The declared release is at or beyond the published fix.")
    if flags == {False}:
        return result("Unaffected","The synthetic application explicitly excludes the case prerequisite.")
    if not flags:
        missing.append("Application prerequisite attestation")
        return result("Potentially affected","The exercise lacks a configuration declaration.")
    matched.append("Synthetic application prerequisite attested")
    return result("Affected","Both the package condition and simulated prerequisite are supported.")
