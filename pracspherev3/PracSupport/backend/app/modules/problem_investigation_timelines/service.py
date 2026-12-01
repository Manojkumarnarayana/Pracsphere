from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.problem_investigation_timelines import problem_investigation_timeline_events, problem_investigation_timeline_profiles

COLLECTION = "problem_investigation_timeline_profiles"
EVENT_COLLECTION = "problem_investigation_timeline_events"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize(row: dict[str, Any] | None):
    if row is None:
        return None
    output = dict(row)
    if "_id" in output:
        output["id"] = str(output.pop("_id"))
    return output


async def list_records(limit: int = 100):
    rows = await q.find(
        await current_pg(),
        problem_investigation_timeline_profiles,
        order_by=problem_investigation_timeline_profiles.c.updated_at.desc().nulls_last(),
        limit=min(max(int(limit), 1), 500),
    )
    return [serialize(row) for row in rows]


async def upsert_record(payload: dict[str, Any]):
    pg = await current_pg()
    key = str(payload["key"]).strip()
    now = utcnow()
    values = {
        "name": str(payload["name"]).strip(),
        "state": str(payload.get("state", "active")),
        "metadata": dict(payload.get("metadata", {})),
        "updated_at": now,
    }
    try:
        async with pg.begin_nested():
            row = await q.upsert(pg, problem_investigation_timeline_profiles, match={"key": key}, set_=values, set_on_insert={"created_at": now})
    except IntegrityError:  # a concurrent request inserted the same key first: update it
        row = await q.update_one(pg, problem_investigation_timeline_profiles, problem_investigation_timeline_profiles.c.key == key, set_=values)
    return serialize(row)


async def record_decision(
    *, key: str, decision: str, reason: str | None,
):
    pg = await current_pg()
    row = await q.get(pg, problem_investigation_timeline_profiles, problem_investigation_timeline_profiles.c.key == key)
    if row is None:
        raise KeyError(key)

    states = {
        'approve': 'approved',
        'reject': 'rejected',
        'request_changes': 'changes_requested',
        'activate': 'active',
        'deactivate': 'inactive',
        'acknowledge': 'acknowledged',
        'recommend': 'recommended',
        'close': 'closed',
    }
    previous = str(row.get("state") or "active")
    next_state = states[decision]
    now = utcnow()
    await q.update_one(pg, problem_investigation_timeline_profiles, problem_investigation_timeline_profiles.c.id == row["_id"], set_={"state": next_state, "updated_at": now})

    event = {
        'resource_key': key,
        'previous_state': previous,
        'next_state': next_state,
        'decision': decision,
        'reason': reason,
        'created_at': now,
    }
    await q.insert(pg, problem_investigation_timeline_events, event)

    return serialize(await q.get_by_id(pg, problem_investigation_timeline_profiles, row["_id"]))
