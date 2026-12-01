from collections import defaultdict, deque
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import metadata
from app.db.engine import current_pg
from app.db.tables.service_impact import service_business_impacts, service_impact_propagation_events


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


async def _topology():
    graph = defaultdict(set)

    collection_names = (
        "service_topology_edges",
        "service_dependencies",
        "cmdb_relationships",
    )

    for collection_name in collection_names:
        table = metadata.tables.get(collection_name)  # none of these has a table: nothing was ever written
        rows = await q.find(await current_pg(), table, limit=50000) if table is not None else []

        for row in rows:
            values = _edge_values(row)

            if values is None:
                continue

            source, target = values
            graph[source].add(target)
            graph[target].add(source)

    return graph


async def propagate_impact(payload, actor_id: str):
    pg = await current_pg()
    root = payload.service_key.upper()
    graph = await _topology()

    direct_impacts = await q.find(pg, service_business_impacts, service_business_impacts.c.service_key == root, order_by=service_business_impacts.c.created_at.desc().nulls_last(), limit=100)

    direct_score = max(
        [
            int(row.get("impact_score", 0))
            for row in direct_impacts
        ]
        or
        [50]
    )

    queue = deque(
        [
            (
                root,
                0,
            )
        ]
    )

    seen = set()
    affected = []

    while queue:
        service_key, depth = queue.popleft()

        if service_key in seen:
            continue

        seen.add(service_key)

        propagated_score = max(
            0,
            direct_score
            -
            depth * 15,
        )

        affected.append(
            {
                "service_key": service_key,
                "depth": depth,
                "impact_score": propagated_score,
            }
        )

        if depth >= payload.maximum_depth:
            continue

        for neighbour in sorted(
            graph.get(service_key, set())
        ):
            if neighbour not in seen:
                queue.append(
                    (
                        neighbour,
                        depth + 1,
                    )
                )

    now = datetime.now(UTC)

    result = await q.insert(pg, service_impact_propagation_events, {
            "root_service_key": root,
            "health_status": payload.health_status,
            "source_event_id": payload.source_event_id,
            "maximum_depth": payload.maximum_depth,
            "direct_impact_score": direct_score,
            "affected_services": affected,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "propagation_event_id": str(result["_id"]),
        "root_service_key": root,
        "affected_services": affected,
    }


async def recent():
    pg = await current_pg()
    rows = await q.find(pg, service_impact_propagation_events, order_by=service_impact_propagation_events.c.created_at.desc().nulls_last(), limit=100)

    return {
        "items": [serialize(row) or {} for row in rows]
    }

