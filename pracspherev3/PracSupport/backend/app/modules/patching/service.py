from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, insert_unique, order
from app.db.tables.patch_rings import patch_jobs, patch_policies
from app.db.tables.patching import patch_counters
from app.db.tables.problem_mi import configuration_items
from app.modules.devops.service import serialize
from app.modules.patching.schema import (
    PatchDecision,
    PatchJobCreate,
    PatchPolicyCreate,
)


async def _next_patch_number():
    counter = await q.upsert(await current_pg(), patch_counters, match={"key": "patch_job"}, inc={"sequence": 1})

    return (
        "PAT"
        +
        str(
            int(
                counter[
                    "sequence"
                ]
            )
        ).zfill(
            7
        )
    )


async def create_policy(
    payload: PatchPolicyCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "ci_keys": [
            key.upper()
            for key in payload.ci_keys
        ],
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        result = await insert_unique(pg, patch_policies, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Patch policy key already exists",
        ) from exc

    return serialize(
        await q.get(pg, patch_policies, *conds(patch_policies, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def list_policies():
    pg = await current_pg()
    documents = await q.find(pg, patch_policies, *conds(patch_policies, {}), order_by=order(patch_policies, [("name", 1)]), limit=5000)

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def create_job(
    payload: PatchJobCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    policy = await q.get(pg, patch_policies, *conds(patch_policies, {
            "key":
                payload.policy_key.upper(),
            "active":
                True,
        }))

    if policy is None:
        raise HTTPException(
            status_code=404,
            detail="Active patch policy not found",
        )

    ci = await q.get(
        await current_pg(),
        configuration_items,
        configuration_items.c.key == payload.ci_key.upper(),
    )

    if ci is None:
        raise HTTPException(
            status_code=404,
            detail="Configuration item not found",
        )

    allowed_cis = policy.get(
        "ci_keys",
        [],
    )

    if (
        allowed_cis
        and
        payload.ci_key.upper()
        not in allowed_cis
    ):
        raise HTTPException(
            status_code=400,
            detail="CI is outside this patch policy scope",
        )

    number = await _next_patch_number()

    now = datetime.now(
        UTC
    )

    approval_required = bool(
        policy.get(
            "approval_required",
            True,
        )
    )

    document = {
        "number":
            number,
        "policy_key":
            policy[
                "key"
            ],
        "ci_key":
            payload.ci_key.upper(),
        "vulnerability_finding_keys":
            payload.vulnerability_finding_keys,
        "package_commands":
            payload.package_commands,
        "notes":
            payload.notes,
        "approval_required":
            approval_required,
        "approval_state": (
            "pending"
            if approval_required
            else "approved"
        ),
        "execution_state": (
            "pending_approval"
            if approval_required
            else "queued"
        ),
        "requested_by":
            actor_id,
        "approved_by": (
            actor_id
            if not approval_required
            else None
        ),
        "approved_at": (
            now
            if not approval_required
            else None
        ),
        "started_at":
            None,
        "completed_at":
            None,
        "summary":
            None,
        "created_at":
            now,
        "updated_at":
            now,
    }

    result = await q.insert(pg, patch_jobs, document)

    return serialize(
        await q.get(pg, patch_jobs, *conds(patch_jobs, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def list_jobs():
    pg = await current_pg()
    documents = await q.find(pg, patch_jobs, *conds(patch_jobs, {}), order_by=order(patch_jobs, [("created_at", -1)]), limit=10000)

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def decide_job(
    *,
    number: str,
    payload: PatchDecision,
    actor_id: str,
):
    pg = await current_pg()
    job = await q.get(pg, patch_jobs, *conds(patch_jobs, {
            "number":
                number
        }))

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Patch job not found",
        )

    if job.get(
        "approval_state"
    ) != "pending":
        raise HTTPException(
            status_code=409,
            detail="Patch approval already decided",
        )

    now = datetime.now(
        UTC
    )

    pg = await current_pg()
    document = await q.update_one(
        pg,
        patch_jobs,
        patch_jobs.c.number == number,
        patch_jobs.c.approval_state == "pending",
        set_={
            "approval_state": payload.decision,
            "execution_state": "queued" if payload.decision == "approved" else "rejected",
            "approval_notes": payload.notes,
            "approved_by": actor_id,
            "approved_at": now,
            "updated_at": now,
        },
    )

    if document is None:
        raise HTTPException(
            status_code=409,
            detail="Patch approval changed concurrently",
        )

    return serialize(
        document
    ) or {}

