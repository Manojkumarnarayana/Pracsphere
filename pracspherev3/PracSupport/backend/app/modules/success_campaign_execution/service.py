from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.success_campaign_execution import customer_success_campaign_actions, customer_success_campaigns, success_campaign_approvals, success_campaign_completion_events, success_campaign_execution_runs


async def request_execution(payload, actor_id: str):
    pg = await current_pg()
    campaign_key = payload.campaign_key.upper()

    campaign = await q.get(pg, customer_success_campaigns, customer_success_campaigns.c.key == campaign_key, customer_success_campaigns.c.active == True)

    if campaign is None:
        raise HTTPException(status_code=404, detail="Customer success campaign not found")

    pending_actions = await q.count(pg, customer_success_campaign_actions, customer_success_campaign_actions.c.campaign_key == campaign_key, customer_success_campaign_actions.c.state == "review_required")

    now = datetime.now(UTC)

    approval = await q.insert(pg, success_campaign_approvals, {
            "campaign_key": campaign_key,
            "pending_action_count": pending_actions,
            "state": "approval_required",
            "requested_by": actor_id,
            "created_at": now,
        })

    return {
        "approval_id": str(approval["_id"]),
        "campaign_key": campaign_key,
        "pending_action_count": pending_actions,
        "state": "approval_required",
    }


async def decide(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.approval_id):
        raise HTTPException(status_code=404, detail="Campaign execution approval not found")

    approval = await q.get(pg, success_campaign_approvals, success_campaign_approvals.c.id == str(payload.approval_id))

    if approval is None:
        raise HTTPException(status_code=404, detail="Campaign execution approval not found")

    if approval.get("state") != "approval_required":
        raise HTTPException(status_code=409, detail="Campaign execution approval already decided")

    state_map = {
        "approve": "approved",
        "reject": "rejected",
        "request_changes": "changes_requested",
    }

    state = state_map[payload.decision]
    now = datetime.now(UTC)

    await q.update_one(pg, success_campaign_approvals, success_campaign_approvals.c.id == str(approval["_id"]), set_={
                "state": state,
                "notes": payload.notes,
                "decided_by": actor_id,
                "decided_at": now,
            })

    run_id = None

    if state == "approved":
        actions = await q.find(pg, customer_success_campaign_actions, customer_success_campaign_actions.c.campaign_key == approval["campaign_key"], customer_success_campaign_actions.c.state == "review_required", limit=10000)

        run = await q.insert(pg, success_campaign_execution_runs, {
                "approval_id": payload.approval_id,
                "campaign_key": approval["campaign_key"],
                "member_count": len(actions),
                "state": "in_progress",
                "created_by": actor_id,
                "created_at": now,
                "updated_at": now,
            })

        run_id = str(run["_id"])

        for action in actions:
            await q.update_one(pg, customer_success_campaign_actions, customer_success_campaign_actions.c.id == str(action["_id"]), set_={
                        "state": "approved_for_execution",
                        "execution_run_id": run_id,
                        "updated_at": now,
                    })

    return {
        "approval_id": payload.approval_id,
        "state": state,
        "execution_run_id": run_id,
    }


async def complete(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.execution_run_id):
        raise HTTPException(status_code=404, detail="Campaign execution run not found")

    run = await q.get(pg, success_campaign_execution_runs, success_campaign_execution_runs.c.id == str(payload.execution_run_id))

    if run is None:
        raise HTTPException(status_code=404, detail="Campaign execution run not found")

    now = datetime.now(UTC)

    event = await q.insert(pg, success_campaign_completion_events, {
            **payload.model_dump(),
            "customer_key": payload.customer_key.upper(),
            "recorded_by": actor_id,
            "created_at": now,
        })

    await q.update(pg, customer_success_campaign_actions, customer_success_campaign_actions.c.execution_run_id == payload.execution_run_id, customer_success_campaign_actions.c.customer_key == payload.customer_key.upper(), set_={
                "state": payload.outcome,
                "completion_notes": payload.notes,
                "updated_at": now,
            })

    actions = await q.find(pg, customer_success_campaign_actions, customer_success_campaign_actions.c.execution_run_id == payload.execution_run_id, limit=10000)

    unfinished = [
        row
        for row in actions
        if row.get("state") in {"approved_for_execution", "review_required"}
    ]

    if not unfinished:
        await q.update_one(pg, success_campaign_execution_runs, success_campaign_execution_runs.c.id == str(run["_id"]), set_={
                    "state": "completed",
                    "completed_at": now,
                    "updated_at": now,
                })

    return {
        "completion_event_id": str(event["_id"]),
        "execution_run_id": payload.execution_run_id,
        "outcome": payload.outcome,
    }


async def summary():
    pg = await current_pg()
    approvals = await q.find(pg, success_campaign_approvals, order_by=success_campaign_approvals.c.created_at.desc().nulls_last(), limit=100)

    runs = await q.find(pg, success_campaign_execution_runs, order_by=success_campaign_execution_runs.c.created_at.desc().nulls_last(), limit=100)

    events = await q.find(pg, success_campaign_completion_events, order_by=success_campaign_completion_events.c.created_at.desc().nulls_last(), limit=200)

    return {
        "approvals": [serialize(row) or {} for row in approvals],
        "runs": [serialize(row) or {} for row in runs],
        "completion_events": [serialize(row) or {} for row in events],
    }

