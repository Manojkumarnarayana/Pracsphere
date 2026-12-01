from collections import defaultdict, deque
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import metadata
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.incident_subscriptions import major_incident_subscriptions
from app.db.tables.service_topology_intelligence import (
    service_blast_radius_events,
    service_customer_impact_overlays,
    service_topology_snapshots,
)


def _edge_values(row):
    pairs = [
        ("source_service_key", "target_service_key"),
        ("from_service_key", "to_service_key"),
        ("parent_service_key", "child_service_key"),
        ("source", "target"),
    ]

    for left, right in pairs:
        source = row.get(left)
        target = row.get(right)

        if source and target:
            return str(source).upper(), str(target).upper()

    return None


async def _graph():
    graph = defaultdict(set)
    directed = []

    for collection_name in (
        "service_topology_edges",
        "service_dependencies",
        "cmdb_relationships",
    ):
        table = metadata.tables.get(collection_name)  # none of these has a table: nothing was ever written
        rows = await q.find(await current_pg(), table, limit=50000) if table is not None else []

        for row in rows:
            values = _edge_values(row)

            if values is None:
                continue

            source, target = values
            graph[source].add(target)
            graph[target].add(source)

            directed.append(
                {
                    "source": source,
                    "target": target,
                    "source_collection": collection_name,
                }
            )

    return graph, directed


async def snapshot(payload, actor_id: str):
    pg = await current_pg()
    graph, directed = await _graph()

    nodes = sorted(
        set(graph.keys())
        |
        {
            target
            for values in graph.values()
            for target in values
        }
    )

    if payload.root_service_key:
        root = payload.root_service_key.upper()
        queue = deque([(root, 0)])
        selected = set()

        while queue:
            node, depth = queue.popleft()

            if node in selected:
                continue

            selected.add(node)

            if depth >= payload.maximum_depth:
                continue

            for neighbour in graph.get(node, set()):
                if neighbour not in selected:
                    queue.append((neighbour, depth + 1))

        nodes = [
            node
            for node in nodes
            if node in selected
        ]

        directed = [
            edge
            for edge in directed
            if edge["source"] in selected
            and edge["target"] in selected
        ]

    now = datetime.now(UTC)

    result = await q.insert(pg, service_topology_snapshots, {
            "root_service_key": payload.root_service_key.upper() if payload.root_service_key else None,
            "maximum_depth": payload.maximum_depth,
            "nodes": nodes,
            "edges": directed,
            "node_count": len(nodes),
            "edge_count": len(directed),
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "snapshot_id": str(result["_id"]),
        "nodes": nodes,
        "edges": directed,
        "node_count": len(nodes),
        "edge_count": len(directed),
    }


async def blast_radius(payload, actor_id: str):
    pg = await current_pg()
    root = payload.root_service_key.upper()
    graph, directed = await _graph()

    queue = deque([(root, 0)])
    seen = set()
    affected = []

    while queue:
        node, depth = queue.popleft()

        if node in seen:
            continue

        seen.add(node)

        affected.append(
            {
                "service_key": node,
                "depth": depth,
                "criticality_weight": max(0, 100 - depth * 15),
            }
        )

        if depth >= payload.maximum_depth:
            continue

        for neighbour in sorted(graph.get(node, set())):
            if neighbour not in seen:
                queue.append((neighbour, depth + 1))

    affected_keys = [
        item["service_key"]
        for item in affected
    ]

    subscriptions = await q.find(pg, major_incident_subscriptions, *conds(major_incident_subscriptions, {"active": True}), limit=10000)

    customers = []

    for subscription in subscriptions:
        service_keys = subscription.get("service_keys", [])

        if not service_keys:
            continue

        matched = sorted(
            set(service_keys)
            &
            set(affected_keys)
        )

        if matched:
            customers.append(
                {
                    "customer_key": subscription["customer_key"],
                    "matched_service_keys": matched,
                    "channels": subscription.get("channels", []),
                }
            )

    now = datetime.now(UTC)

    event = await q.insert(pg, service_blast_radius_events, {
            "root_service_key": root,
            "maximum_depth": payload.maximum_depth,
            "affected_services": affected,
            "affected_customer_count": len(customers),
            "created_by": actor_id,
            "created_at": now,
        })

    overlay = await q.insert(pg, service_customer_impact_overlays, {
            "blast_radius_event_id": str(event["_id"]),
            "root_service_key": root,
            "customers": customers,
            "created_at": now,
        })

    return {
        "blast_radius_event_id": str(event["_id"]),
        "customer_impact_overlay_id": str(overlay["_id"]),
        "root_service_key": root,
        "affected_services": affected,
        "affected_customers": customers,
    }


async def recent():
    pg = await current_pg()
    blasts = await q.find(pg, service_blast_radius_events, *conds(service_blast_radius_events, {}), order_by=order(service_blast_radius_events, [("created_at", -1)]), limit=100)

    snapshots = await q.find(pg, service_topology_snapshots, *conds(service_topology_snapshots, {}), order_by=order(service_topology_snapshots, [("created_at", -1)]), limit=50)

    return {
        "blast_radius": [serialize(row) or {} for row in blasts],
        "snapshots": [serialize(row) or {} for row in snapshots],
    }

