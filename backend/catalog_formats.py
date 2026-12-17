"""Strict, offline subset of fictional catalogue exports. Never resolve links."""
import json
import math
import re
from typing import Literal, Annotated

from defusedxml import ElementTree as xml
from graphql import build_ast_schema, parse, validate_schema
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, field_validator

from observations import identity

Env = Literal["production", "uat", "qa", "development", "testing", "sandbox", "unknown"]
Protocol = Literal["REST", "SOAP", "GraphQL"]
Text = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]*$")]
PATH = re.compile(r"/(?:[A-Za-z0-9_{}-]+/)*[A-Za-z0-9_{}-]*")
METHODS = {"GET", "POST", "PATCH", "PUT", "DELETE", "HEAD", "OPTIONS", "TRACE"}


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    synthetic: Literal[True]
    host: str
    name: Text
    at: AwareDatetime

    @field_validator("host")
    @classmethod
    def reserved(cls, value):
        host = identity(value)
        if not host.endswith(".example"):
            raise ValueError
        return host


class Site(Entry):
    source: Literal["website", "approved"]
    service: Text
    environment: Env | None = None
    description: Text | None = None
    tier: Env | None = None
    documented: bool | None = None
    exposure: Literal["external", "internal", "unknown"] = "unknown"


class Service(Entry):
    base: str
    version: Text

    @field_validator("base")
    @classmethod
    def local_path(cls, value):
        if len(value) > 100 or not PATH.fullmatch(value):
            raise ValueError
        return value.rstrip("/") or "/"


class Document(Service):
    source: Literal["openapi", "swagger", "wsdl", "graphql"]
    document: dict | str


class Gateway(Service):
    source: Literal["gateway"]
    protocol: Protocol
    operation: Annotated[str, Field(max_length=160)]
    authentication: Literal["none", "Bearer", "API key", "Basic", "OAuth2"] | None = None


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def guard(item, depth=0):
    if depth > 20:
        raise ValueError
    if isinstance(item, dict):
        for key, value in item.items():
            if len(key) > 160 or "\x00" in key or key.startswith("$") or key in ("externalValue", "externalDocs"):
                raise ValueError
            guard(value, depth+1)
    elif isinstance(item, list):
        for value in item:
            guard(value, depth+1)
    elif isinstance(item, str) and ("\x00" in item or len(item) > 12000):
        raise ValueError
    elif isinstance(item, float) and not math.isfinite(item):
        raise ValueError


def check_operation(protocol, value):
    if protocol == "REST":
        method, path = value.split(" ", 1)
        if method not in METHODS or not PATH.fullmatch(path):
            raise ValueError
    elif protocol == "GraphQL":
        if not re.fullmatch(r"(Query|Mutation|Subscription)\.[_A-Za-z][_A-Za-z0-9]*", value):
            raise ValueError
    elif not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", value):
        raise ValueError
    return value


def security(rules, schemes):
    if not isinstance(rules, list):
        raise ValueError
    alternatives = set()
    for group in rules:
        if not isinstance(group, dict):
            raise ValueError
        methods = []
        for key, scopes in group.items():
            if not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes):
                raise ValueError
            definition = schemes[key]
            kind = definition["type"]
            if kind == "http":
                kind = definition["scheme"].lower()
            methods.append({"bearer":"Bearer", "apiKey":"API key", "basic":"Basic",
                            "oauth2":"OAuth2", "openIdConnect":"OpenID Connect",
                            "mutualTLS":"Mutual TLS"}[kind])
        alternatives.add(" + ".join(sorted(methods)) or "none")
    return " or ".join(sorted(alternatives)) or "none"


def rest(entry):
    doc = entry.document
    v3 = entry.source == "openapi"
    if (not isinstance(doc, dict) or doc["info"]["version"] != entry.version
            or doc["info"]["title"] != entry.name or not isinstance(doc["paths"], dict)):
        raise ValueError
    if v3:
        if not re.fullmatch(r"3\.\d+\.\d+", doc["openapi"]):
            raise ValueError
        schemes = doc.get("components", {}).get("securitySchemes", {})
    else:
        if doc["swagger"] != "2.0":
            raise ValueError
        schemes = doc.get("securityDefinitions", {})
    if not isinstance(schemes, dict):
        raise ValueError
    if "security" in doc:
        security(doc["security"], schemes)
    for path, spec in doc["paths"].items():
        for method, details in spec.items():
            if method in ("summary", "description", "parameters"):
                continue
            if (not isinstance(details, dict) or not isinstance(details.get("responses"), dict)
                    or not details["responses"] or not all(
                        isinstance(response, dict) and isinstance(response.get("description"), str)
                        for response in details["responses"].values())):
                raise ValueError
            key = check_operation("REST", method.upper()+" "+path)
            scope = "operation" if "security" in details else "global" if "security" in doc else "missing"
            auth = security(details.get("security", doc.get("security")), schemes) if scope != "missing" else None
            yield key, auth, scope


def soap(content):
    ns = "{http://schemas.xmlsoap.org/wsdl/}"
    root = xml.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    if root.tag != ns+"definitions" or any(
        node.tag.split("}")[-1] in ("import","include","redefine") for node in root.iter()
    ):
        raise ValueError
    for op in root.findall(f"{ns}portType/{ns}operation"):
        yield check_operation("SOAP", op.attrib["name"]), None, "missing"


def graph(content):
    schema = build_ast_schema(parse(content, max_tokens=1000))
    if validate_schema(schema):
        raise ValueError
    for name, root in (("Query", schema.query_type), ("Mutation", schema.mutation_type),
                       ("Subscription", schema.subscription_type)):
        if root:
            for field in root.fields:
                yield check_operation("GraphQL", name+"."+field), None, "missing"


def decode(line):
    if len(line) > 24000:
        raise ValueError
    raw = json.loads(line, object_pairs_hook=unique)
    guard(raw)
    if not isinstance(raw, dict) or raw.get("synthetic") is not True or not isinstance(raw.get("at"), str):
        raise ValueError
    source = raw["source"]
    cls = Site if source in ("website","approved") else Gateway if source == "gateway" else Document
    item = cls.model_validate_json(json.dumps(raw))
    if not 2000 <= item.at.year <= 2100:
        raise ValueError
    if isinstance(item, Site):
        return item, raw, None, []
    if isinstance(item, Gateway):
        return item, raw, item.protocol, [(check_operation(item.protocol, item.operation),
                                           item.authentication, "gateway")]
    if source in ("openapi","swagger"):
        protocol, ops = "REST", list(rest(item))
    else:
        if not isinstance(item.document, str):
            raise ValueError
        protocol, ops = (("SOAP", list(soap(item.document))) if source == "wsdl"
                         else ("GraphQL", list(graph(item.document))))
    if not ops or len(ops) > 100 or len({op[0] for op in ops}) != len(ops):
        raise ValueError
    return item, raw, protocol, ops
