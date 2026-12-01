import hashlib,json
from datetime import UTC,datetime
from app.db.base import is_object_id, object_id
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.provenance_integrity import outcome_provenance_integrity_snapshots
from app.db.tables.outcome_provenance import outcome_provenance_edges, outcome_provenance_nodes, outcome_provenance_snapshots
from app.db.compat import conds
from app.db.tables.customer_success_portfolio import customer_outcome_attributions

def _canonical(value):
    return json.dumps(value,separators=(",",":"),sort_keys=True,default=str)

async def snapshot(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.attribution_id):
        raise HTTPException(status_code=404,detail="Outcome attribution not found")
    attribution=await q.get(pg, customer_outcome_attributions, *conds(customer_outcome_attributions, {"_id":object_id(payload.attribution_id)}))
    if attribution is None:
        raise HTTPException(status_code=404,detail="Outcome attribution not found")
    graph=await q.get(pg, outcome_provenance_snapshots, outcome_provenance_snapshots.c.attribution_id == payload.attribution_id, order_by=outcome_provenance_snapshots.c.created_at.desc().nulls_last())
    nodes=await q.find(pg, outcome_provenance_nodes, limit=10000)
    edges=await q.find(pg, outcome_provenance_edges, outcome_provenance_edges.c.attribution_id == payload.attribution_id, limit=10000)
    node_keys=set()
    if graph:
        node_keys.add(graph.get("attribution_node_key"))
        node_keys.update(graph.get("evidence_node_keys",[]))
    scoped_nodes=[n for n in nodes if n.get("node_key") in node_keys]
    node_hashes={str(n["node_key"]):hashlib.sha256(_canonical(serialize(n) or {}).encode()).hexdigest() for n in scoped_nodes}
    edge_hashes={str(e["edge_key"]):hashlib.sha256(_canonical(serialize(e) or {}).encode()).hexdigest() for e in edges}
    root=hashlib.sha256(_canonical({"nodes":node_hashes,"edges":edge_hashes}).encode()).hexdigest()
    now=datetime.now(UTC)
    result=await q.insert(pg, outcome_provenance_integrity_snapshots, {
        "attribution_id":payload.attribution_id,"graph_snapshot_id":str(graph["_id"]) if graph else None,
        "node_hashes":node_hashes,"edge_hashes":edge_hashes,"root_hash":root,"created_by":actor_id,"created_at":now
    })
    return {"integrity_snapshot_id":str(result["_id"]),"root_hash":root,"node_count":len(node_hashes),"edge_count":len(edge_hashes)}

async def graph_view(attribution_id:str):
    pg = await current_pg()
    if not is_object_id(attribution_id):
        raise HTTPException(status_code=404,detail="Outcome attribution not found")
    snap=await q.get(pg, outcome_provenance_integrity_snapshots, outcome_provenance_integrity_snapshots.c.attribution_id == attribution_id, order_by=outcome_provenance_integrity_snapshots.c.created_at.desc().nulls_last())
    graph=await q.get(pg, outcome_provenance_snapshots, outcome_provenance_snapshots.c.attribution_id == attribution_id, order_by=outcome_provenance_snapshots.c.created_at.desc().nulls_last())
    if graph is None:
        return {"nodes":[],"edges":[],"integrity":serialize(snap) if snap else None}
    keys=set([graph.get("attribution_node_key"),*graph.get("evidence_node_keys",[])])
    nodes=await q.find(pg, outcome_provenance_nodes, outcome_provenance_nodes.c.node_key.in_([k for k in keys if k]), limit=10000)
    edges=await q.find(pg, outcome_provenance_edges, outcome_provenance_edges.c.attribution_id == attribution_id, limit=10000)
    return {"nodes":[serialize(r) or {} for r in nodes],"edges":[serialize(r) or {} for r in edges],"integrity":serialize(snap) if snap else None}

async def summary():
    pg = await current_pg()
    rows=await q.find(pg, outcome_provenance_integrity_snapshots, order_by=outcome_provenance_integrity_snapshots.c.created_at.desc().nulls_last(), limit=100)
    return {"snapshots":[serialize(r) or {} for r in rows]}
