from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
from app.db.query import DESCENDING
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.provenance_evidence import provenance_evidence_manifests, provenance_verification_history

COLLECTION = "provenance_evidence_manifests"
EVENT_COLLECTION = "provenance_verification_history"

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
    cursor = (await q.find(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {}), order_by=order(provenance_evidence_manifests, [("updated_at", DESCENDING)]), limit=min(max(limit, 1), 500)))
    rows = cursor
    return [serialize(row) for row in rows]

async def upsert_record(payload: dict[str, Any]):
    pg = await current_pg()
    now = utcnow()
    key = str(payload["key"]).strip()
    await q.upsert(pg, provenance_evidence_manifests, match=match_of({"key": key}), **update_args(provenance_evidence_manifests, {
            "$set": {
                "key": key,
                "name": str(payload["name"]).strip(),
                "state": str(payload.get("state", "active")),
                "metadata": dict(payload.get("metadata", {})),
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        }))
    return serialize(await q.get(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {"key": key})))

async def record_decision(key: str, decision: str, reason: str | None):
    pg = await current_pg()
    row = await q.get(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {"key": key}))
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
    await q.update_one(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {"_id": row["_id"]}), **update_args(provenance_evidence_manifests, {"$set": {"state": transitions[decision], "updated_at": now}}))
    event = {"resource_key": key, "decision": decision, "reason": reason, "created_at": now}
    if EVENT_COLLECTION == COLLECTION:
        await q.update_one(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {"_id": row["_id"]}), **update_args(provenance_evidence_manifests, {"$push": {"decision_history": event}}))
    else:
        await q.insert(pg, provenance_verification_history, event)
    return serialize(await q.get(pg, provenance_evidence_manifests, *conds(provenance_evidence_manifests, {"_id": row["_id"]})))
