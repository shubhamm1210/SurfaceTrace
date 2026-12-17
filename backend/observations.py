"""Adapters for the fictional classroom JSONL format only."""
import ipaddress
import json
import re
from datetime import timezone
from pathlib import Path

from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "datasets/synthetic/observations.jsonl"
APPROVED = ROOT / "datasets/reference/approved.json"
RANGES = [ipaddress.ip_network(n) for n in
          ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")]


def identity(value):
    if not isinstance(value, str) or not value.isascii() or not 1 <= len(value) <= 253:
        raise ValueError
    name = value.lower().removesuffix(".")
    if name.endswith(".example") and all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
        for part in name.split(".")
    ):
        return name
    if "%" in value:
        raise ValueError
    ip = ipaddress.ip_address(value)
    if not any(ip in block for block in RANGES):
        raise ValueError
    return str(ip)


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    synthetic: StrictBool
    at: AwareDatetime
    source: Literal["dns", "historical", "certificate", "rdap", "network", "hosting", "inventory"]


class Dns(Record):
    name: str
    rr: Literal["A", "AAAA", "CNAME", "NS", "MX"]
    value: str

    def subjects(self):
        name, value = identity(self.name), identity(self.value)
        if not name.endswith(".example"):
            raise ValueError
        if self.rr in ("A", "AAAA"):
            if ipaddress.ip_address(value).version != (4 if self.rr == "A" else 6):
                raise ValueError
        elif not value.endswith(".example"):
            raise ValueError
        return {name, value}


class Certificate(Record):
    issuer: Literal["Demo CA"]
    sans: list[str]

    def subjects(self):
        if not 1 <= len(self.sans) <= 32:
            raise ValueError
        return {identity(name) for name in self.sans}


class Single(Record):
    subject: str

    def subjects(self):
        return {identity(self.subject)}


class Registration(Single):
    registrant: Literal["violet", "partner", "other"]


class Inventory(Single):
    custodian: Literal["violet", "partner", "other"]


class Network(Single):
    asn: int

    def subjects(self):
        if not 64496 <= self.asn <= 64511:
            raise ValueError
        return {str(ipaddress.ip_address(identity(self.subject)))}


class Hosting(Single):
    service: Literal["cloud", "cdn", "hosting"]
    shared: bool


ADAPTERS = {"dns": Dns, "historical": Dns, "certificate": Certificate,
            "rdap": Registration, "inventory": Inventory, "network": Network, "hosting": Hosting}


def parse(line):
    if len(line) > 4096:
        raise ValueError
    raw = json.loads(line)
    if not isinstance(raw, dict) or raw.get("synthetic") is not True:
        raise ValueError
    record = ADAPTERS[raw["source"]].model_validate_json(line)
    stamp = record.at.astimezone(timezone.utc)
    if not 2000 <= stamp.year <= 2100:
        raise ValueError
    return raw, stamp, sorted(record.subjects())


def approved(path=APPROVED):
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError
    return {identity(name) for name in rows}
