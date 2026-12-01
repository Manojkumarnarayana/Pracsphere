from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from app.db.query import DESCENDING
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, group_count, match_of, order, update_args
from app.db.tables.recommended_interventions import (
    delivery_recommended_interventions_events,
    delivery_recommended_interventions_records,
)

COLLECTION = "delivery_recommended_interventions_records"
EVENT_COLLECTION = "delivery_recommended_interventions_events"
INDEX_PREFIX = "b71_11"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize(row: dict[str, Any] | None):
    if row is None:
        return None
    output = dict(row)
    if "_id" in output:
        output["id"] = str(output.pop("_id"))
    return output


async def list_records(*, limit: int = 100, state: str | None = None, project_key: str | None = None, program_key: str | None = None, portfolio_key: str | None = None, client_key: str | None = None, rag_status: str | None = None):
    pg = await current_pg()
    query: dict[str, Any] = {}
    if state:
        query["state"] = state
    if project_key:
        query["project_key"] = project_key
    if program_key:
        query["program_key"] = program_key
    if portfolio_key:
        query["portfolio_key"] = portfolio_key
    if client_key:
        query["client_key"] = client_key
    if rag_status:
        query["rag_status"] = rag_status
    cursor = (await q.find(pg, delivery_recommended_interventions_records, *conds(delivery_recommended_interventions_records, query), order_by=order(delivery_recommended_interventions_records, [("updated_at", DESCENDING)]), limit=min(max(int(limit), 1), 500)))
    return [serialize(row) for row in cursor]


async def get_record(key: str):
    pg = await current_pg()
    return serialize(await q.get(pg, delivery_recommended_interventions_records, *conds(delivery_recommended_interventions_records, {"key": key})))


async def upsert_record(payload: dict[str, Any]):
    pg = await current_pg()
    key = str(payload["key"]).strip()
    now = utcnow()
    values = dict(payload)
    values["key"] = key
    values["name"] = str(payload["name"]).strip()
    values["state"] = str(payload.get("state", "draft"))
    values["updated_at"] = now
    await q.upsert(pg, delivery_recommended_interventions_records, match=match_of({"key": key}), **update_args(delivery_recommended_interventions_records, {"$set": values, "$setOnInsert": {"created_at": now}}))
    return await get_record(key)


async def record_decision(*, key: str, decision: str, reason: str | None):
    pg = await current_pg()
    row = await q.get(pg, delivery_recommended_interventions_records, *conds(delivery_recommended_interventions_records, {"key": key}))
    if row is None:
        raise KeyError(key)
    states = {
        "submit": "submitted",
        "review": "under_review",
        "approve": "approved",
        "reject": "rejected",
        "publish": "published",
        "activate": "active",
        "deactivate": "inactive",
        "complete": "completed",
        "close": "closed",
        "reopen": "open",
        "archive": "archived",
    }
    previous_state = str(row.get("state", "draft"))
    next_state = states[decision]
    now = utcnow()
    await q.update_one(pg, delivery_recommended_interventions_records, *conds(delivery_recommended_interventions_records, {"_id": row["_id"]}), **update_args(delivery_recommended_interventions_records, {"$set": {"state": next_state, "updated_at": now}}))
    await q.insert(pg, delivery_recommended_interventions_events, {
        "resource_key": key,
        "previous_state": previous_state,
        "next_state": next_state,
        "decision": decision,
        "reason": reason,
        "human_decision": True,
        "created_at": now,
    })
    return await get_record(key)


async def history(key: str, *, limit: int = 100):
    pg = await current_pg()
    cursor = (await q.find(pg, delivery_recommended_interventions_events, *conds(delivery_recommended_interventions_events, {"resource_key": key}), order_by=order(delivery_recommended_interventions_events, [("created_at", DESCENDING)]), limit=min(max(int(limit), 1), 500)))
    return [serialize(row) for row in cursor]


async def state_summary():
    pg = await current_pg()
    rows = await group_count(pg, delivery_recommended_interventions_records, "state")
    return [{"state": row.get("_id"), "count": int(row.get("count", 0))} for row in rows]
