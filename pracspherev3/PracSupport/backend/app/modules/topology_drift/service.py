from datetime import UTC, datetime

from app.db.base import is_object_id, object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.topology_drift import topology_graph_views
from app.db.tables.topology_change_governance import topology_drift_alerts, topology_drift_snapshots


def _edge_key(edge):
    return (
        str(edge.get("source", "")).upper(),
        str(edge.get("target", "")).upper(),
    )


async def _view(view_id: str | None, offset: int):
    pg = await current_pg()
    if view_id:
        if not is_object_id(view_id):
            raise HTTPException(status_code=404, detail="Topology graph view not found")

        row = await q.get(pg, topology_graph_views, *conds(topology_graph_views, {"_id": object_id(view_id)}))

        if row is None:
            raise HTTPException(status_code=404, detail="Topology graph view not found")

        return row

    rows = await q.find(pg, topology_graph_views, order_by=order(topology_graph_views, [("created_at", -1)]), limit=1, offset=offset)

    return rows[0] if rows else None


async def detect_drift(payload, actor_id: str):
    pg = await current_pg()
    current = await _view(payload.current_graph_view_id, 0)
    previous = await _view(payload.previous_graph_view_id, 1)

    if current is None or previous is None:
        return {
            "state": "insufficient_history",
        }

    current_nodes = {
        str(row.get("service_key", "")).upper()
        for row in current.get("nodes", [])
    }

    previous_nodes = {
        str(row.get("service_key", "")).upper()
        for row in previous.get("nodes", [])
    }

    current_edges = {
        _edge_key(row)
        for row in current.get("edges", [])
    }

    previous_edges = {
        _edge_key(row)
        for row in previous.get("edges", [])
    }

    added_nodes = sorted(current_nodes - previous_nodes)
    removed_nodes = sorted(previous_nodes - current_nodes)
    added_edges = sorted(current_edges - previous_edges)
    removed_edges = sorted(previous_edges - current_edges)

    drift_count = (
        len(added_nodes)
        +
        len(removed_nodes)
        +
        len(added_edges)
        +
        len(removed_edges)
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, topology_drift_snapshots, {
            "previous_graph_view_id": str(previous["_id"]),
            "current_graph_view_id": str(current["_id"]),
            "added_nodes": added_nodes,
            "removed_nodes": removed_nodes,
            "added_edges": added_edges,
            "removed_edges": removed_edges,
            "drift_count": drift_count,
            "created_by": actor_id,
            "created_at": now,
        })

    alert = None

    if drift_count >= payload.alert_threshold:
        alert_result = await q.insert(pg, topology_drift_alerts, {
                "drift_snapshot_id": str(result["_id"]),
                "drift_count": drift_count,
                "state": "open",
                "severity": (
                    "high"
                    if drift_count >= payload.alert_threshold * 5
                    else "medium"
                ),
                "created_at": now,
            })

        alert = {
            "alert_id": str(alert_result["_id"]),
            "state": "open",
        }

    return {
        "drift_snapshot_id": str(result["_id"]),
        "drift_count": drift_count,
        "added_nodes": added_nodes,
        "removed_nodes": removed_nodes,
        "added_edges": added_edges,
        "removed_edges": removed_edges,
        "alert": alert,
    }


async def summary():
    pg = await current_pg()
    snapshots = await q.find(pg, topology_drift_snapshots, order_by=order(topology_drift_snapshots, [("created_at", -1)]), limit=100)

    alerts = await q.find(pg, topology_drift_alerts, order_by=order(topology_drift_alerts, [("created_at", -1)]), limit=200)

    return {
        "snapshots": [serialize(row) or {} for row in snapshots],
        "alerts": [serialize(row) or {} for row in alerts],
    }

