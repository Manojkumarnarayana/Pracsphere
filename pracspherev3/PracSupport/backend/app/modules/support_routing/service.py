from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.support_handoffs import support_regions
from app.db.tables.support_routing import support_routing_events, support_routing_policies


async def upsert_region(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    await q.upsert(pg, support_regions, match=match_of({
            "key":
                key
        }), **update_args(support_regions, {
            "$set": {
                **payload.model_dump(),
                "key":
                    key,
                "support_group_key":
                    payload.support_group_key.upper(),
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, support_regions, *conds(support_regions, {
                "key":
                    key
            }))
    ) or {}


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    await q.upsert(pg, support_routing_policies, match=match_of({
            "key":
                key
        }), **update_args(support_routing_policies, {
            "$set": {
                **payload.model_dump(),
                "key":
                    key,
                "service_key":
                    (
                        payload.service_key.upper()
                        if payload.service_key
                        else None
                    ),
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, support_routing_policies, *conds(support_routing_policies, {
                "key":
                    key
            }))
    ) or {}


def _region_is_open(region, now_utc):
    local = now_utc.astimezone(
        ZoneInfo(
            region[
                "timezone"
            ]
        )
    )

    hour = local.hour
    start = int(
        region[
            "start_hour"
        ]
    )
    end = int(
        region[
            "end_hour"
        ]
    )

    if start == end:
        return True

    if start < end:
        return start <= hour < end

    return hour >= start or hour < end


async def route_case(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    regions = await q.find(pg, support_regions, *conds(support_regions, {
            "active":
                True
        }), order_by=order(support_regions, [("key", 1)]), limit=10000)

    open_regions = [
        region
        for region in regions
        if _region_is_open(
            region,
            now,
        )
    ]

    selected = (
        open_regions[
            0
        ]
        if open_regions
        else (
            regions[
                0
            ]
            if regions
            else None
        )
    )

    if selected is None:
        return {
            "case_id":
                payload.case_id,
            "state":
                "unroutable",
            "reason":
                "No active support region configured",
        }

    result = await q.insert(pg, support_routing_events, {
            "case_id":
                payload.case_id,
            "customer_tier":
                payload.customer_tier,
            "service_key":
                (
                    payload.service_key.upper()
                    if payload.service_key
                    else None
                ),
            "region_key":
                selected[
                    "key"
                ],
            "support_group_key":
                selected[
                    "support_group_key"
                ],
            "region_open":
                selected in open_regions,
            "routed_by":
                actor_id,
            "created_at":
                now,
        })

    return {
        "routing_event_id":
            str(
                result["_id"]
            ),
        "case_id":
            payload.case_id,
        "region_key":
            selected[
                "key"
            ],
        "support_group_key":
            selected[
                "support_group_key"
            ],
        "region_open":
            selected in open_regions,
    }

