"""Offline graph projection of the fictional workspace. No network actions."""
import networkx as nx
from fastapi import APIRouter,Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

import catalog_api,priorities,pipeline
from public_advisories import digest
from component_lab import package_decision
from db import session
from models import Asset,Evidence,PriorityFinding

router=APIRouter()


@router.get("/relationships")
def project(db:Session=Depends(session)):
    feed,supply,history=priorities.sources(db)
    graph=nx.MultiDiGraph()

    def node(key,label,kind,**data):
        graph.add_node(key,id=key,label=label,kind=kind,synthetic=kind!="Advisory",**data)
        return key

    def link(a,b,relation,source,at,record,state="Observed"):
        if a not in graph or b not in graph:
            return
        graph.add_edge(a,b,id=a+"~"+b+"~"+relation,source=a,target=b,relation=relation,state=state,
                       evidence=[dict(id=str(source),source=relation,observed=at,record=record)])

    for n in supply["nodes"]:
        graph.add_node(n["id"],**n)
    for edge in supply["edges"]:
        if edge["relation"]!="Advisory":
            graph.add_edge(edge["source"],edge["target"],**edge)
    hosts={n["label"]:n["id"] for n in supply["nodes"] if n["kind"]=="Asset"}
    assets={}
    for asset in db.scalars(select(Asset).filter_by(synthetic=True)):
        key=hosts.setdefault(asset.hostname,"asset-"+str(asset.id))
        assets[asset.id]=node(key,asset.hostname,"Asset",asset_id=str(asset.id))
        if asset.owner and asset.owner.synthetic:
            owner="org" if asset.owner.name=="Synthetic Violet Bank" else "payment"
            if owner in graph and graph.nodes[owner]["label"]==asset.owner.name:
                link(owner,key,"Registered asset",asset.id,asset.created_at,asset.owner.name,"Declared")
        if asset.hostname.endswith(".example"):
            domain=asset.hostname.split(".",1)[1]
            if domain.endswith(".example"):
                root=node("domain-"+domain,domain,"Domain")
                link(root,key,"Name association",asset.id,asset.created_at,asset.hostname,"Inferred")
    for e in db.scalars(select(Evidence).filter_by(synthetic=True,evidence_type="fixture-observation")):
        key=node("obs-"+str(e.id),e.source+" · "+str(e.id)[:6],"Infrastructure",observation=e.observation)
        link(assets.get(e.asset_id),key,"Observation",e.id,e.observed_at,e.observation)
    for s in catalog_api.websites(db=db):
        if s.synthetic:
            key=node("site-"+str(s.id),s.name,"Website")
            link(assets.get(s.asset_id),key,"Website",s.id,s.last_seen,s.model_dump(mode="json"))
    for op in catalog_api.operations(db):
        if op.synthetic:
            key=node("api-"+str(op.id),op.operation,"API")
            link(assets.get(op.asset_id),key,"Operation",op.id,max(o.at for o in op.observations),op.model_dump(mode="json"))
    components=pipeline.inventory(db).get("products", {})
    for cid,(row,tech) in components.items():
        if cid not in graph:
            node(cid,tech["product"],"Component",observation=row)
        link(hosts.get(row["host"]),cid,"Technology",tech["evidence_id"],row["observed"],row,tech["verification"])
    for record in feed["records"]:
        key=node(record["id"],record["id"],"Advisory",alias=record["alias"])
        for cid,(row,tech) in components.items():
            if record["purl"]!=tech["purl"]:
                continue
            result=package_decision(row,tech,record)
            decision=node(cid+"-"+key,result["state"],"Decision",observation=result)
            link(cid,decision,"Applicability",tech["evidence_id"],row["observed"],result,result["state"])
            link(decision,key,"Advisory",history[-1].id,record["modified"],record["ranges"],result["state"])
    paths=[]
    supply_hash = digest(supply)
    for finding in db.scalars(select(PriorityFinding).filter_by(active=True,synthetic=True)):
        item=finding.history[-1]
        evidence = item["evidence"]
        if item["advisory"] and (not history or evidence.get("snapshot_id") != str(history[-1].id)
                                 or evidence.get("supply_hash") != supply_hash):
            continue
        key=node("risk-"+str(finding.id),item["band"]+" · "+str(finding.id)[:5],"Finding",
                 observation=dict(category=item["category"],status=finding.status,service=item["service"],
                                  advisory=item["advisory"],gaps=item["gaps"]))
        cid=item["evidence"].get("component",{}).get("id")
        parent=cid+"-"+item["advisory"] if cid else hosts.get(item["host"])
        link(parent,key,"Priority",item["hash"],item["calculated"],item["remediation"],item["confidence"])
        for p in item["paths"]:
            if item["applicability"]=="Unaffected":
                continue
            trail=p["path"]+[parent,key]
            if len(trail)<=9 and len(set(trail))==len(trail) and nx.is_path(graph,trail):
                paths.append(dict(label=p["service"]+" · "+item["advisory"]+" · "+cid,path=trail))
    return dict(nodes=list(graph.nodes.values()),edges=[e for _,_,e in graph.edges(data=True)],
                paths=sorted(paths,key=lambda p:p["label"]))
