import os
from datetime import UTC, datetime

from app.db.base import is_object_id, object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.governed_action_canary import governed_action_canary_runs
from app.db.tables.governed_action_canary import governed_action_compensation_events, governed_action_compensation_requests, governed_action_contracts
from app.db.compat import conds
from app.db.tables.governed_action_adapters import governed_action_execution_requests


async def create_canary(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.execution_request_id):
        raise HTTPException(status_code=404, detail="Governed action request not found")

    request = await q.get(pg, governed_action_execution_requests, *conds(governed_action_execution_requests, {"_id": object_id(payload.execution_request_id)}))

    if request is None:
        raise HTTPException(status_code=404, detail="Governed action request not found")

    contract = await q.get(pg, governed_action_contracts, governed_action_contracts.c.key == payload.contract_key.upper(), governed_action_contracts.c.active == True)

    if contract is None:
        raise HTTPException(status_code=409, detail="Governed action contract is not active")

    if request.get("dry_run_state") != "passed":
        raise HTTPException(status_code=409, detail="Governed action dry run must pass before canary")

    if request.get("adapter_key") != contract["adapter_key"]:
        raise HTTPException(status_code=409, detail="Canary contract adapter mismatch")

    if request.get("action_type") != contract["action_type"]:
        raise HTTPException(status_code=409, detail="Canary contract action mismatch")

    now = datetime.now(UTC)

    result = await q.insert(pg, governed_action_canary_runs, {
            "execution_request_id": payload.execution_request_id,
            "contract_key": contract["key"],
            "canary_percent": payload.canary_percent,
            "state": "queued",
            "execution_enabled": (
                os.getenv(
                    "PRACSUPPORT_GOVERNED_ACTION_CANARY_ENABLED",
                    "false",
                ).lower()
                ==
                "true"
            ),
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    return {
        "canary_run_id": str(result["_id"]),
        "state": "queued",
        "execution_enabled": (
            os.getenv(
                "PRACSUPPORT_GOVERNED_ACTION_CANARY_ENABLED",
                "false",
            ).lower()
            ==
            "true"
        ),
    }


async def request_compensation(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.canary_run_id):
        raise HTTPException(status_code=404, detail="Governed action canary run not found")

    canary = await q.get_by_id(pg, governed_action_canary_runs, object_id(payload.canary_run_id))

    if canary is None:
        raise HTTPException(status_code=404, detail="Governed action canary run not found")

    if canary.get("state") != "completed":
        raise HTTPException(status_code=409, detail="Only completed canary runs can request compensation")

    contract = await q.get(pg, governed_action_contracts, governed_action_contracts.c.key == canary["contract_key"], governed_action_contracts.c.active == True)

    if contract is None or not contract.get("rollback_supported"):
        raise HTTPException(status_code=409, detail="Compensating action is not supported")

    now = datetime.now(UTC)

    result = await q.insert(pg, governed_action_compensation_requests, {
            "canary_run_id": payload.canary_run_id,
            "execution_request_id": canary["execution_request_id"],
            "contract_key": canary["contract_key"],
            "compensation_action_type": contract.get("rollback_action_type"),
            "reason": payload.reason,
            "state": "approval_required",
            "requested_by": actor_id,
            "created_at": now,
        })

    return {
        "compensation_request_id": str(result["_id"]),
        "state": "approval_required",
        "automatic_compensation": False,
    }


async def decide_compensation(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.compensation_request_id):
        raise HTTPException(status_code=404, detail="Compensation request not found")

    request = await q.get_by_id(pg, governed_action_compensation_requests, object_id(payload.compensation_request_id))

    if request is None:
        raise HTTPException(status_code=404, detail="Compensation request not found")

    if request.get("state") != "approval_required":
        raise HTTPException(status_code=409, detail="Compensation request already decided")

    state = "approved" if payload.decision == "approve" else "rejected"
    now = datetime.now(UTC)

    await q.update_one(pg, governed_action_compensation_requests, governed_action_compensation_requests.c.id == str(request["_id"]), set_={
                "state": state,
                "notes": payload.notes,
                "decided_by": actor_id,
                "decided_at": now,
            })

    event = await q.insert(pg, governed_action_compensation_events, {
            "compensation_request_id": payload.compensation_request_id,
            "decision": payload.decision,
            "state": state,
            "automatic_execution": False,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "event_id": str(event["_id"]),
        "state": state,
        "automatic_execution": False,
    }


async def summary():
    pg = await current_pg()
    canaries = await q.find(pg, governed_action_canary_runs, order_by=governed_action_canary_runs.c.created_at.desc(), limit=200)

    compensation = await q.find(pg, governed_action_compensation_requests, order_by=governed_action_compensation_requests.c.created_at.desc(), limit=200)

    return {
        "canary_runs": [serialize(row) or {} for row in canaries],
        "compensation_requests": [serialize(row) or {} for row in compensation],
    }


