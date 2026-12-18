"""Two reviewed fictional graphs. No path, host, document or URL input."""
from collections import defaultdict
import json
import networkx as nx

from component_lab import exercise, PIN, catalogue
from observations import ROOT
from public_advisories import digest, require

FIXTURES = {
    "demo": ("datasets/synthetic/supply.json","489cdab908a8ae1b2da3bff62a129b847b81e33844c1563dd2471ab120fb2aa2"),
    "held": ("evaluation/supply-held.json","bf25304f29923ef08b5d310de991e971336e18096bb080beaca2fb79960f14cc")
}
LIMIT = 6


def build(mode):
    """Explicit demonstration and evaluation entry point."""
    products, decisions = exercise("demo")
    return assemble(mode, products, decisions, catalogue()["records"])


def assemble(mode, products, decisions, advisory_records):
    """Combine explicit supply declarations with the selected inventory."""
    filename, pin = FIXTURES[mode]
    data = json.loads((ROOT/filename).read_text(encoding="utf8"))
    require(digest(data)==pin and data["synthetic"] is True)
    graph = nx.DiGraph()
    observed = data["observed"]
    claims = defaultdict(dict)

    def node(key,kind,label,**info):
        graph.add_node(key,id=key,kind=kind,label=label,synthetic=kind!="Advisory",**info)

    def claim(a,b,source,signal,record):
        item = dict(source=source,signal=signal,record=record,observed=observed)
        claims[a,b][digest(item)] = item

    node("org","Organisation","Synthetic Violet Bank")
    for key,label in data["services"].items():
        node(key,"Service",label)
        claim("org",key,"Service register","inventory",label)
    for key,label in data["assets"].items():
        node(key,"Asset",label)
    for key,(label,category) in data["providers"].items():
        node(key,"Provider",label,category=category)
    for key,(row,tech) in products.items():
        if tech["purl"]:
            node(key,"Component",tech["product"]+" "+(tech["version"] or "?"),
                 identity=tech["purl"],version=tech["version"],ecosystem=tech["purl"].split("/")[0][4:],
                 gaps=tech["gaps"],observation=row)
    for record in data["links"]:
        a,b,signal=record.split()
        claim(a,b,"Provider register",signal,record)
    bom=data["bom"]
    require(bom["bomFormat"]=="CycloneDX" and bom["specVersion"]=="1.5")
    for item in bom["dependencies"]:
        for target in item["dependsOn"]:
            claim(item["ref"],target,"CycloneDX 1.5","inventory",item)
    for ref,targets in data["packages"].items():
        for target in targets:
            claim(ref,target,"Package inventory","inventory",dict(ref=ref,dependencies=targets))
    duplicates=(len(data["links"])+sum(len(d["dependsOn"]) for d in bom["dependencies"])
                +sum(map(len,data["packages"].values()))+len(data["services"])
                -sum(map(len,claims.values())))
    for (a,b),records in claims.items():
        if b not in graph:
            node(b,"Missing","Unresolved reference",gaps=["Component declaration absent"])
        signals={r["signal"] for r in records.values()}
        state="Confirmed"
        if signals & {"missing","disputed"} or graph.nodes[b]["kind"]=="Missing":
            state="Unknown"
        elif signals=={"observation"}:
            state="Inferred"
        relation=("Supports" if a=="org" else "Includes" if graph.nodes[b]["kind"] in
                  ("Component","Missing") else "Uses")
        graph.add_edge(a,b,id=a+"~"+b,source=a,target=b,relation=relation,state=state,
                       evidence=[dict(id=k,**v) for k,v in records.items()])

    # Reachability is calculated before adding terminal advisory references.
    dependencies=[]
    confirmed=nx.subgraph_view(graph,filter_edge=lambda u,v:graph[u][v]["state"]=="Confirmed")
    for root in list(graph):
        paths=nx.single_source_shortest_path(graph,root,cutoff=LIMIT)
        paths.update(nx.single_source_shortest_path(confirmed,root,cutoff=LIMIT))
        for target,path in paths.items():
            if target==root:
                continue
            steps=[graph[u][v] for u,v in zip(path,path[1:])]
            dependencies.append(dict(root=root,target=target,path=path,depth=len(steps),
                gaps=[f"{e['source']} → {e['target']} · {e['state']}" for e in steps if e["state"]!="Confirmed"]))
    service_paths=[p for p in dependencies if p["root"] in data["services"]]
    cycles=[sorted(c) for c in nx.strongly_connected_components(graph) if len(c)>1]
    for key in graph:
        graph.nodes[key]["services"]=[data["services"][p["root"]] for p in service_paths if p["target"]==key]
    impacts=[]
    refs={r["id"]:r for r in advisory_records}
    for (component,cve),decision in decisions.items():
        source=refs[cve]
        node(cve,"Advisory",cve,alias=source["alias"],modified=source["modified"],snapshot=PIN)
        state=decision["state"]
        graph.add_edge(component,cve,id=component+"~"+cve,source=component,target=cve,
            relation="Advisory",state=state,evidence=[dict(id=source["alias"],observed=source["modified"],
            source="OSV",record=decision)])
        if state=="Unaffected":
            continue
        for path in service_paths:
            if path["target"]!=component:
                continue
            gaps=path["gaps"]+decision["missing"]+decision["conflicts"]
            if state=="Potentially affected":
                gaps.append("Deployment unconfirmed")
            impacts.append(dict(service=data["services"][path["root"]],component=component,
                advisory=cve,applicability=state,depth=path["depth"],path=path["path"]+[cve],
                status="Potential impact" if state=="Affected" and not gaps else "Review required",
                gaps=gaps,reason=decision["reason"]))
    providers=[]
    for key in data["providers"]:
        incoming=[v for _,_,v in graph.in_edges(key,data=True)]
        states={e["state"] for e in incoming}
        state="Unknown" if not states or "Unknown" in states else "Inferred" if "Inferred" in states else "Confirmed"
        info=graph.nodes[key]
        providers.append(dict(**info,verification=state,observed=observed,
            confidence={"Confirmed":"Declared","Inferred":"Limited","Unknown":"Insufficient"}[state],
            incoming=incoming,concentration=len(info["services"])))
    return dict(providers=providers,nodes=list(graph.nodes.values()),edges=list(e for _,_,e in graph.edges(data=True)),
                dependencies=dependencies,impacts=impacts,cycles=cycles,duplicates=duplicates,
                observed=observed,limit=LIMIT,fixture=pin,catalogue=PIN)
