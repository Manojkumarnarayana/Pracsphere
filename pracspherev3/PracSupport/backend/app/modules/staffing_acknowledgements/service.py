from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.staffing_acknowledgements import staffing_acknowledgement_events as EVENTS, staffing_shift_acknowledgements as RECORDS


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
    rows = await q.find(pg, RECORDS, order_by=RECORDS.c.updated_at.desc(), limit=min(max(limit, 1), 500))
    return [serialize(row) for row in rows]

async def upsert_record(payload: dict[str, Any]):
    pg = await current_pg()
    now = utcnow()
    key = str(payload["key"]).strip()
    await q.upsert(pg, RECORDS, match={"key": key}, set_={
                "key": key,
                "name": str(payload["name"]).strip(),
                "state": str(payload.get("state", "active")),
                "metadata": dict(payload.get("metadata", {})),
                "updated_at": now,
            }, set_on_insert={"created_at": now})
    return serialize(await q.get(pg, RECORDS, RECORDS.c.key == key))

async def record_decision(key: str, decision: str, reason: str | None):
    pg = await current_pg()
    row = await q.get(pg, RECORDS, RECORDS.c.key == key)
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
    await q.update_one(pg, RECORDS, RECORDS.c.id == str(row["_id"]), set_={"state": transitions[decision], "updated_at": now})
    event = {"resource_key": key, "decision": decision, "reason": reason, "created_at": now}
    await q.insert(pg, EVENTS, event)
    return serialize(await q.get_by_id(pg, RECORDS, row["_id"]))
