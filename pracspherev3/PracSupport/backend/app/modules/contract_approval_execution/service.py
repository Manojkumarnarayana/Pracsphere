from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import is_object_id
from app.db.engine import current_pg
from app.db.tables.approval_availability import contract_approval_requests as car
from app.db.tables.contract_approval_execution import contract_approval_actions, contract_approval_escalations, contract_approval_stages


async def initialize_request(approval_request_id: str, actor_id: str):
    pg = await current_pg()
    if not is_object_id(approval_request_id):
        raise HTTPException(status_code=404, detail="Approval request not found")

    request = await q.get_by_id(pg, car, approval_request_id)

    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found")

    roles = request.get("required_roles", [])
    now = datetime.now(UTC)

    existing = await q.count(pg, contract_approval_stages, contract_approval_stages.c.approval_request_id == approval_request_id)

    if existing:
        return {
            "approval_request_id": approval_request_id,
            "created_stages": 0,
        }

    for sequence, role in enumerate(roles, start=1):
        await q.insert(pg, contract_approval_stages, {
                "approval_request_id": approval_request_id,
                "role": role,
                "sequence": sequence,
                "state": "pending" if sequence == 1 else "waiting",
                "due_at": now + timedelta(hours=48),
                "created_by": actor_id,
                "created_at": now,
                "updated_at": now,
            })

    if not roles:
        await q.update_one(pg, car, car.c.id == str(request["_id"]), set_={
                    "state": "approved",
                    "approved_at": now,
                    "updated_at": now,
                })

    return {
        "approval_request_id": approval_request_id,
        "created_stages": len(roles),
    }


async def decide_stage(stage_id: str, payload, actor_id: str, actor_roles: list[str]):
    pg = await current_pg()
    if not is_object_id(stage_id):
        raise HTTPException(status_code=404, detail="Approval stage not found")

    stage = await q.get(pg, contract_approval_stages, contract_approval_stages.c.id == str(stage_id))

    if stage is None:
        raise HTTPException(status_code=404, detail="Approval stage not found")

    if stage.get("state") != "pending":
        raise HTTPException(status_code=409, detail="Approval stage is not pending")

    required_role = stage.get("role")

    if required_role and required_role not in set(actor_roles) and "*" not in set(actor_roles):
        raise HTTPException(status_code=403, detail="Actor does not hold required approval role")

    now = datetime.now(UTC)
    new_state = "approved" if payload.decision == "approve" else "rejected"

    await q.update_one(pg, contract_approval_stages, contract_approval_stages.c.id == str(stage["_id"]), set_={
                "state": new_state,
                "decision": payload.decision,
                "notes": payload.notes,
                "decided_by": actor_id,
                "decided_at": now,
                "updated_at": now,
            })

    await q.insert(pg, contract_approval_actions, {
            "approval_request_id": stage["approval_request_id"],
            "stage_id": stage_id,
            "sequence": stage["sequence"],
            "role": required_role,
            "decision": payload.decision,
            "notes": payload.notes,
            "actor_id": actor_id,
            "created_at": now,
        })

    request_id = stage["approval_request_id"]

    if payload.decision == "reject":
        await q.update_one(pg, car, car.c.id == str(request_id), set_={
                    "state": "rejected",
                    "rejected_at": now,
                    "updated_at": now,
                })
    else:
        next_stage = await q.get(pg, contract_approval_stages, contract_approval_stages.c.approval_request_id == request_id, contract_approval_stages.c.sequence > stage["sequence"], contract_approval_stages.c.state == "waiting", order_by=contract_approval_stages.c.sequence.asc().nulls_first())

        if next_stage:
            await q.update_one(pg, contract_approval_stages, contract_approval_stages.c.id == str(next_stage["_id"]), set_={
                        "state": "pending",
                        "activated_at": now,
                        "updated_at": now,
                    })
        else:
            await q.update_one(pg, car, car.c.id == str(request_id), set_={
                        "state": "approved",
                        "approved_at": now,
                        "updated_at": now,
                    })

    return serialize(
        await q.get(pg, contract_approval_stages, contract_approval_stages.c.id == str(stage["_id"]))
    ) or {}


async def escalate_overdue():
    pg = await current_pg()
    now = datetime.now(UTC)

    rows = await q.find(pg, contract_approval_stages, contract_approval_stages.c.state == "pending", contract_approval_stages.c.due_at < now, limit=10000)

    escalated = []

    for row in rows:
        already = await q.get(pg, contract_approval_escalations, contract_approval_escalations.c.stage_id == str(row["_id"]), contract_approval_escalations.c.state == "open")

        if already:
            continue

        result = await q.insert(pg, contract_approval_escalations, {
                "approval_request_id": row["approval_request_id"],
                "stage_id": str(row["_id"]),
                "role": row.get("role"),
                "reason": "approval_stage_overdue",
                "state": "open",
                "created_at": now,
            })

        escalated.append(str(result["_id"]))

    return escalated

