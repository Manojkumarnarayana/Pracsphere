import os
from datetime import UTC, datetime

import httpx
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.governed_case_ai import governed_case_ai_profiles, governed_case_ai_runs


async def upsert_profile(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, governed_case_ai_profiles, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "governance_source": "Batch20/21",
                "controlled_action_execution": "forbidden",
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, governed_case_ai_profiles, governed_case_ai_profiles.c.key == key)
    ) or {}


async def analyze(payload, actor_id: str):
    pg = await current_pg()
    profile = await q.get(pg, governed_case_ai_profiles, governed_case_ai_profiles.c.key == payload.profile_key.upper(), governed_case_ai_profiles.c.active == True)

    if profile is None:
        raise HTTPException(
            status_code=409,
            detail="Governed case AI profile is not active",
        )

    if os.getenv(
        "PRACSUPPORT_GOVERNED_CASE_AI_ENABLED",
        "false",
    ).lower() != "true":
        raise HTTPException(
            status_code=409,
            detail="Governed case AI execution is disabled",
        )

    endpoint = (
        profile.get("endpoint")
        or
        os.getenv("PRACSUPPORT_GOVERNED_AI_URL")
    )

    if not endpoint:
        raise HTTPException(
            status_code=409,
            detail="Governed AI endpoint is not configured",
        )

    governance_envelope = {
        "governance_source": "Batch20/21",
        "policy_key": profile["batch20_21_policy_key"],
        "prompt_version": profile.get("prompt_version", "v1"),
        "model": profile["model"],
        "controlled_action_execution": False,
        "human_review_required": True,
    }

    request_payload = {
        "task": "case_intelligence",
        "case": {
            "case_id": payload.case_id,
            "title": payload.title,
            "description": payload.description,
        },
        "requested_outputs": payload.requested_outputs,
        "governance": governance_envelope,
    }

    now = datetime.now(UTC)

    run = await q.insert(pg, governed_case_ai_runs, {
            "case_id": payload.case_id,
            "profile_key": profile["key"],
            "model": profile["model"],
            "policy_key": profile["batch20_21_policy_key"],
            "prompt_version": profile.get("prompt_version", "v1"),
            "requested_outputs": payload.requested_outputs,
            "state": "running",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    run_id = str(run["_id"])

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                endpoint.rstrip("/") + "/analyze",
                json=request_payload,
            )
            response.raise_for_status()
            result = response.json()

        state = "review_required"
        error = None

    except Exception as exc:
        result = None
        state = "failed"
        error = str(exc)

    finished = datetime.now(UTC)

    await q.update_one(pg, governed_case_ai_runs, governed_case_ai_runs.c.id == str(run["_id"]), set_={
                "state": state,
                "result": result,
                "error": error,
                "controlled_actions_executed": False,
                "human_review_required": True,
                "completed_at": finished,
                "updated_at": finished,
            })

    if state == "failed":
        raise HTTPException(
            status_code=502,
            detail="Governed case AI execution failed: " + error,
        )

    return {
        "run_id": run_id,
        "state": state,
        "result": result,
        "governance": governance_envelope,
        "controlled_actions_executed": False,
    }


async def recent_runs():
    pg = await current_pg()
    rows = await q.find(pg, governed_case_ai_runs, order_by=governed_case_ai_runs.c.created_at.desc().nulls_last(), limit=100)

    return {
        "items": [serialize(row) or {} for row in rows]
    }

