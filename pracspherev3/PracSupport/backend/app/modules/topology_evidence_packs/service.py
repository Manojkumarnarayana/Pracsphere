import hashlib
import json
from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import is_object_id
from app.db.engine import current_pg
from app.db.tables.topology_change_governance import change_requests, topology_drift_snapshots
from app.db.tables.topology_change_decisions import topology_change_correlations, topology_change_decisions
from app.db.tables.topology_evidence_packs import topology_change_evidence_packs


def _hash(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


async def build(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.decision_id):
        raise HTTPException(status_code=404, detail="Topology change decision not found")

    decision = await q.get_by_id(pg, topology_change_decisions, payload.decision_id)

    if decision is None:
        raise HTTPException(status_code=404, detail="Topology change decision not found")

    correlation = await q.get_by_id(pg, topology_change_correlations, decision["correlation_id"])

    drift = None
    change = None

    if correlation:
        if is_object_id(correlation["drift_snapshot_id"]):
            drift = await q.get_by_id(pg, topology_drift_snapshots, correlation["drift_snapshot_id"])

        if is_object_id(correlation["change_id"]):
            change = await q.get_by_id(pg, change_requests, correlation["change_id"])

    pack = {
        "decision": serialize(decision) or {},
        "correlation": serialize(correlation) if correlation else None,
        "drift": serialize(drift) if drift else None,
        "change": serialize(change) if change else None,
    }

    integrity_hash = _hash(pack)
    now = datetime.now(UTC)

    result = await q.insert(pg, topology_change_evidence_packs, {
            "decision_id": payload.decision_id,
            "pack": pack,
            "integrity_hash": integrity_hash,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "evidence_pack_id": str(result["_id"]),
        "integrity_hash": integrity_hash,
        "pack": pack,
    }


async def summary():
    pg = await current_pg()
    packs = await q.find(pg, topology_change_evidence_packs, order_by=topology_change_evidence_packs.c.created_at.desc(), limit=100)

    return {
        "packs": [serialize(r) or {} for r in packs],
    }


