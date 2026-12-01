from datetime import UTC, datetime

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.problem_mi import service_portfolio_items
from app.modules.devops.service import serialize
from app.db.tables.service_impact import service_business_impacts


async def upsert_service(payload, actor_id: str):
    now = datetime.now(UTC)
    key = payload.key.upper()

    row = await q.upsert(
        await current_pg(),
        service_portfolio_items,
        match={"key": key},
        set_={
            **payload.model_dump(),
            "key": key,
            "updated_by": actor_id,
            "updated_at": now,
        },
        set_on_insert={
            "created_by": actor_id,
            "created_at": now,
        },
    )

    return serialize(row) or {}


async def record_business_impact(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    result = await q.insert(pg, service_business_impacts, {
            **payload.model_dump(),
            "service_key":
                payload.service_key.upper(),
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return {
        "impact_id":
            str(
                result["_id"]
            )
    }


async def portfolio():
    services = await q.find(
        await current_pg(),
        service_portfolio_items,
        service_portfolio_items.c.active.is_(True),
        order_by=service_portfolio_items.c.name.asc().nulls_first(),
        limit=10000,
    )

    return {
        "total": len(services),
        "items": [serialize(row) or {} for row in services],
    }

