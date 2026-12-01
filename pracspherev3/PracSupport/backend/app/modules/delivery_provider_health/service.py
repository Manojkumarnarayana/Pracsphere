from datetime import UTC, datetime, timedelta

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.notifications import notification_outbox
from app.db.tables.delivery_provider_health import communication_dead_letters, delivery_provider_health_snapshots, delivery_provider_profiles
from app.db.compat import conds
from app.db.tables.communication_delivery import communication_delivery_receipts, communication_retry_jobs


async def upsert_profile(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, delivery_provider_profiles, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, delivery_provider_profiles, delivery_provider_profiles.c.key == key)
    ) or {}


async def capture_health(actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=24)

    profiles = await q.find(pg, delivery_provider_profiles, delivery_provider_profiles.c.active == True, limit=1000)

    snapshots = []

    for profile in profiles:
        channel = profile["channel"]

        receipts = await q.find(pg, communication_delivery_receipts, *conds(communication_delivery_receipts, {
                "channel": channel,
                "created_at": {"$gte": cutoff},
            }), limit=100000)

        total = len(receipts)
        failed = sum(
            1
            for row in receipts
            if row.get("status") in {"failed", "bounced"}
        )

        failure_rate = (
            failed / total * 100
            if total
            else 0.0
        )

        state = (
            "degraded"
            if failure_rate >= float(profile["failure_threshold_percent"])
            else "healthy"
        )

        result = await q.insert(pg, delivery_provider_health_snapshots, {
                "provider_key": profile["key"],
                "channel": channel,
                "window_hours": 24,
                "receipt_count": total,
                "failure_count": failed,
                "failure_rate_percent": round(failure_rate, 2),
                "state": state,
                "created_by": actor_id,
                "created_at": now,
            })

        snapshots.append(
            {
                "snapshot_id": str(result["_id"]),
                "provider_key": profile["key"],
                "state": state,
                "failure_rate_percent": round(failure_rate, 2),
            }
        )

    return {
        "items": snapshots,
        "total": len(snapshots),
    }


async def process_dead_letters():
    pg = await current_pg()
    exhausted = await q.find(pg, communication_retry_jobs, *conds(communication_retry_jobs, {
            "state": "exhausted",
        }), limit=200)

    created = 0
    now = datetime.now(UTC)

    for job in exhausted:
        notification_id = job["notification_id"]

        existing = await q.get(pg, communication_dead_letters, communication_dead_letters.c.notification_id == notification_id, communication_dead_letters.c.state == "open")

        if existing:
            continue

        notification = None

        if is_object_id(notification_id):
            notification = await q.get_by_id(await current_pg(), notification_outbox, notification_id)

        await q.insert(pg, communication_dead_letters, {
                "notification_id": notification_id,
                "retry_job_id": str(job["_id"]),
                "payload": serialize(notification) if notification else None,
                "reason": "retry_exhausted",
                "state": "open",
                "created_at": now,
            })

        created += 1

    return created


async def requeue(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.dead_letter_id):
        raise HTTPException(status_code=404, detail="Dead letter not found")

    dead_letter = await q.get(pg, communication_dead_letters, communication_dead_letters.c.id == str(payload.dead_letter_id))

    if dead_letter is None:
        raise HTTPException(status_code=404, detail="Dead letter not found")

    if dead_letter.get("state") != "open":
        raise HTTPException(status_code=409, detail="Dead letter already handled")

    notification_id = dead_letter["notification_id"]

    if not is_object_id(notification_id):
        raise HTTPException(status_code=409, detail="Dead letter notification reference is invalid")

    notification = await q.get_by_id(await current_pg(), notification_outbox, notification_id)

    if notification is None:
        raise HTTPException(status_code=404, detail="Original notification not found")

    now = datetime.now(UTC)

    await q.update_one(
        await current_pg(),
        notification_outbox,
        notification_outbox.c.id == str(notification["_id"]),
        set_={"state": "queued", "dead_letter_requeued_at": now},
    )

    await q.update_one(pg, communication_dead_letters, communication_dead_letters.c.id == str(dead_letter["_id"]), set_={
                "state": "requeued",
                "requeued_by": actor_id,
                "requeued_at": now,
            })

    return {
        "dead_letter_id": payload.dead_letter_id,
        "state": "requeued",
    }


async def summary():
    pg = await current_pg()
    providers = await q.find(pg, delivery_provider_profiles, delivery_provider_profiles.c.active == True, order_by=delivery_provider_profiles.c.name.asc().nulls_first(), limit=1000)

    health = await q.find(pg, delivery_provider_health_snapshots, order_by=delivery_provider_health_snapshots.c.created_at.desc().nulls_last(), limit=100)

    dead_letters = await q.find(pg, communication_dead_letters, order_by=communication_dead_letters.c.created_at.desc().nulls_last(), limit=200)

    return {
        "providers": [serialize(row) or {} for row in providers],
        "health": [serialize(row) or {} for row in health],
        "dead_letters": [serialize(row) or {} for row in dead_letters],
    }

