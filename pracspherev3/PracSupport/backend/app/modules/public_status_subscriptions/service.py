from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.public_status_subscriptions import public_status_delivery_events, public_status_subscriptions

COLLECTION = "public_status_subscriptions"
EVENT_COLLECTION = "public_status_delivery_events"

def utcnow():
    return datetime.now(timezone.utc)

def serialize(row):
    if row is None:
        return None
    out = dict(row)
    if "_id" in out:
        out["id"] = str(out.pop("_id"))
    return out

async def list_records(limit=100):
    pg = await current_pg()
    cursor = await q.find(pg, public_status_subscriptions, order_by=public_status_subscriptions.c.updated_at.desc().nulls_last(), limit=min(max(limit, 1), 500))
    rows = cursor
    return [serialize(row) for row in rows]

async def upsert_record(payload: dict[str, Any]):
    pg = await current_pg()
    now = utcnow()
    key = str(payload["key"]).strip()
    await q.upsert(pg, public_status_subscriptions, match={"key": key}, set_={
                "key": key,
                "name": str(payload["name"]).strip(),
                "state": str(payload.get("state", "active")),
                "metadata": dict(payload.get("metadata", {})),
                "updated_at": now,
            }, set_on_insert={"created_at": now})
    return serialize(await q.get(pg, public_status_subscriptions, public_status_subscriptions.c.key == key))

async def record_decision(key: str, decision: str, reason: str | None):
    pg = await current_pg()
    row = await q.get(pg, public_status_subscriptions, public_status_subscriptions.c.key == key)
    if row is None:
        raise KeyError(key)
    transitions = {
        "approve": "approved",
        "reject": "rejected",
        "request_changes": "changes_requested",
        "abort": "aborted",
        "resume": "resume_requested",
        "acknowledge": "acknowledged",
        "decline": "declined",
    }
    now = utcnow()
    await q.update_one(pg, public_status_subscriptions, public_status_subscriptions.c.id == str(row["_id"]), set_={"state": transitions[decision], "updated_at": now})
    event = {"resource_key": key, "decision": decision, "reason": reason, "created_at": now}
    if EVENT_COLLECTION == COLLECTION:
        await q.update_one(pg, public_status_subscriptions, public_status_subscriptions.c.id == str(row["_id"]), push={"decision_history": event})
    else:
        await q.insert(pg, public_status_delivery_events, event)
    return serialize(await q.get(pg, public_status_subscriptions, public_status_subscriptions.c.id == str(row["_id"])))
