from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import is_object_id
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.major_incident_experience import support_handoff_queue
from app.db.tables.support_handoffs import support_handoff_events, support_regions


def _parse(value: str | None):
    if not value:
        return None

    parsed = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)

    return parsed.astimezone(UTC)


def _open(region, now_utc):
    local = now_utc.astimezone(
        ZoneInfo(region["timezone"])
    )

    start = int(region["start_hour"])
    end = int(region["end_hour"])
    hour = local.hour

    if start == end:
        return True

    if start < end:
        return start <= hour < end

    return hour >= start or hour < end


async def _next_region(from_region_key: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    regions = await q.find(pg, support_regions, *conds(support_regions, {"active": True}), order_by=order(support_regions, [("key", 1)]), limit=10000)

    candidates = [
        region
        for region in regions
        if region["key"] != from_region_key.upper()
        and _open(region, now)
    ]

    if candidates:
        return candidates[0]

    fallback = [
        region
        for region in regions
        if region["key"] != from_region_key.upper()
    ]

    return fallback[0] if fallback else None


async def queue_handoff(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    target = None

    if payload.to_region_key:
        target = await q.get(pg, support_regions, *conds(support_regions, {
                "key": payload.to_region_key.upper(),
                "active": True,
            }))
    else:
        target = await _next_region(
            payload.from_region_key,
        )

    if target is None:
        raise HTTPException(
            status_code=409,
            detail="No target support region is available",
        )

    due_at = _parse(payload.due_at) or (
        now + timedelta(minutes=30)
    )

    result = await q.insert(pg, support_handoff_queue, {
            "case_id": payload.case_id,
            "from_region_key": payload.from_region_key.upper(),
            "to_region_key": target["key"],
            "target_group_key": target["support_group_key"],
            "reason": payload.reason,
            "due_at": due_at,
            "state": "queued",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    handoff_id = str(result["_id"])

    await q.insert(pg, support_handoff_events, {
            "handoff_id": handoff_id,
            "event_type": "queued",
            "actor_id": actor_id,
            "created_at": now,
        })

    return {
        "handoff_id": handoff_id,
        "state": "queued",
        "to_region_key": target["key"],
        "target_group_key": target["support_group_key"],
        "due_at": due_at,
    }


async def claim_handoff(handoff_id: str, payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(handoff_id):
        raise HTTPException(status_code=404, detail="Support handoff not found")

    now = datetime.now(UTC)

    result = await q.update_one(pg, support_handoff_queue, support_handoff_queue.c.id == handoff_id,
                                support_handoff_queue.c.state.in_(["queued", "overdue"]),
                                set_={
                "state": "claimed",
                "claimed_by": payload.user_id,
                "claimed_at": now,
                "updated_at": now,
            })

    if result is None:
        raise HTTPException(
            status_code=409,
            detail="Support handoff cannot be claimed",
        )

    await q.insert(pg, support_handoff_events, {
            "handoff_id": handoff_id,
            "event_type": "claimed",
            "user_id": payload.user_id,
            "actor_id": actor_id,
            "created_at": now,
        })

    return {
        "handoff_id": handoff_id,
        "state": "claimed",
        "claimed_by": payload.user_id,
    }


async def complete_handoff(handoff_id: str, actor_id: str):
    pg = await current_pg()
    if not is_object_id(handoff_id):
        raise HTTPException(status_code=404, detail="Support handoff not found")

    now = datetime.now(UTC)

    result = await q.update_one(pg, support_handoff_queue, support_handoff_queue.c.id == handoff_id,
                                support_handoff_queue.c.state == "claimed",
                                set_={
                "state": "completed",
                "completed_by": actor_id,
                "completed_at": now,
                "updated_at": now,
            })

    if result is None:
        raise HTTPException(
            status_code=409,
            detail="Support handoff must be claimed before completion",
        )

    await q.insert(pg, support_handoff_events, {
            "handoff_id": handoff_id,
            "event_type": "completed",
            "actor_id": actor_id,
            "created_at": now,
        })

    return {
        "handoff_id": handoff_id,
        "state": "completed",
    }


async def process_overdue():
    pg = await current_pg()
    now = datetime.now(UTC)

    rows = await q.find(pg, support_handoff_queue, support_handoff_queue.c.state == "queued",
                        support_handoff_queue.c.due_at <= now, limit=500)

    for row in rows:
        handoff_id = str(row["_id"])

        await q.update_one(pg, support_handoff_queue, support_handoff_queue.c.id == row["_id"],
                           set_={"state": "overdue", "updated_at": now})

        await q.insert(pg, support_handoff_events, {
                "handoff_id": handoff_id,
                "event_type": "overdue",
                "created_at": now,
            })

    return len(rows)


async def queue_summary():
    pg = await current_pg()
    rows = await q.find(pg, support_handoff_queue, support_handoff_queue.c.state.in_(["queued", "overdue", "claimed"]),
                        order_by=support_handoff_queue.c.due_at.asc().nulls_first(), limit=500)

    return {
        "items": [serialize(row) or {} for row in rows],
        "total": len(rows),
    }

