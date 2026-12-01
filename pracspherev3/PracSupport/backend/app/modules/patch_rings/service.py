from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.devops.service import serialize
from app.modules.patch_rings.schema import PatchRingCreate, PatchRolloutCreate
from app.modules.patching.schema import PatchJobCreate
from app.modules.patching.service import create_job
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, insert_unique, order, update_args
from app.db.tables.ai_platform import managed_endpoints
from app.db.tables.patch_rings import patch_jobs, patch_policies, patch_rings, patch_rollout_counters, patch_rollouts


async def _next_rollout_number():
    counter = await q.upsert(await current_pg(), patch_rollout_counters, match={"key": "rollout"}, inc={"sequence": 1})

    return (
        "ROL"
        +
        str(
            int(
                counter["sequence"]
            )
        ).zfill(7)
    )


async def create_ring(
    payload: PatchRingCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "endpoint_keys": [
            key.upper()
            for key in payload.endpoint_keys
        ],
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await insert_unique(pg, patch_rings, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Patch ring key already exists",
        ) from exc

    return serialize(
        await q.get(pg, patch_rings, *conds(patch_rings, {"_id": result["_id"]}))
    ) or {}


async def list_rings():
    pg = await current_pg()
    documents = await q.find(pg, patch_rings, *conds(patch_rings, {"active": True}), order_by=order(patch_rings, [("order", 1), ("name", 1)]), limit=5000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def create_rollout(
    payload: PatchRolloutCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    rings = await q.find(pg, patch_rings, *conds(patch_rings, {
            "key": {
                "$in": [
                    key.upper()
                    for key in payload.ring_keys
                ]
            },
            "active": True,
        }), order_by=order(patch_rings, [("order", 1)]), limit=5000)

    if len(rings) != len(set(payload.ring_keys)):
        raise HTTPException(
            status_code=400,
            detail="One or more patch rings are missing or inactive",
        )

    policy = await q.get(pg, patch_policies, *conds(patch_policies, {
            "key": payload.patch_policy_key.upper(),
            "active": True,
        }))

    if policy is None:
        raise HTTPException(
            status_code=404,
            detail="Patch policy not found",
        )

    now = datetime.now(UTC)
    number = await _next_rollout_number()

    document = {
        "rollout_number": number,
        "name": payload.name,
        "patch_policy_key": payload.patch_policy_key.upper(),
        "vulnerability_finding_keys":
            payload.vulnerability_finding_keys,
        "package_commands":
            payload.package_commands,
        "ring_keys": [
            ring["key"]
            for ring in rings
        ],
        "current_ring_key": None,
        "current_ring_started_at": None,
        "state": "draft",
        "notes": payload.notes,
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    result = await q.insert(pg, patch_rollouts, document)

    return serialize(
        await q.get(pg, patch_rollouts, *conds(patch_rollouts, {"_id": result["_id"]}))
    ) or {}


async def list_rollouts():
    pg = await current_pg()
    documents = await q.find(pg, patch_rollouts, *conds(patch_rollouts, {}), order_by=order(patch_rollouts, [("created_at", -1)]), limit=5000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def _endpoints_for_ring(
    ring: dict,
):
    pg = await current_pg()
    explicit = ring.get(
        "endpoint_keys",
        [],
    )

    if explicit:
        return await q.find(pg, managed_endpoints, *conds(managed_endpoints, {
                "endpoint_key": {
                    "$in": explicit
                },
                "state": "active",
            }), limit=20000)

    query: dict[str, Any] = {
        "state": "active"
    }

    if ring.get("environment"):
        query["environment"] = ring["environment"]

    return await q.find(pg, managed_endpoints, *conds(managed_endpoints, query), limit=20000)


async def _start_ring(
    rollout: dict,
    ring_key: str,
):
    pg = await current_pg()
    ring = await q.get(pg, patch_rings, *conds(patch_rings, {
            "key": ring_key,
            "active": True,
        }))

    if ring is None:
        raise HTTPException(
            status_code=404,
            detail="Patch ring not found",
        )

    endpoints = await _endpoints_for_ring(
        ring,
    )

    created_jobs = []

    for endpoint in endpoints:
        ci_key = endpoint.get("ci_key")

        if not ci_key:
            continue

        existing = await q.get(pg, patch_jobs, *conds(patch_jobs, {
                "rollout_number":
                    rollout["rollout_number"],
                "ring_key":
                    ring_key,
                "ci_key":
                    ci_key,
            }))

        if existing:
            continue

        job = await create_job(
            PatchJobCreate(
                policy_key=
                    rollout["patch_policy_key"],
                ci_key=
                    ci_key,
                vulnerability_finding_keys=
                    rollout.get(
                        "vulnerability_finding_keys",
                        [],
                    ),
                package_commands=
                    rollout.get(
                        "package_commands",
                        [],
                    ),
                notes=(
                    f"Patch rollout "
                    f"{rollout['rollout_number']} "
                    f"ring {ring_key}"
                ),
            ),
            actor_id="patch-rollout",
        )

        await q.update_one(pg, patch_jobs, *conds(patch_jobs, {"number": job["number"]}), **update_args(patch_jobs, {
                "$set": {
                    "rollout_number":
                        rollout["rollout_number"],
                    "ring_key":
                        ring_key,
                }
            }))

        created_jobs.append(job["number"])

    now = datetime.now(UTC)

    await q.update_one(pg, patch_rollouts, *conds(patch_rollouts, {
            "_id": rollout["_id"]
        }), **update_args(patch_rollouts, {
            "$set": {
                "current_ring_key":
                    ring_key,
                "current_ring_started_at":
                    now,
                "state":
                    "running",
                "updated_at":
                    now,
            }
        }))

    return {
        "ring_key": ring_key,
        "jobs_created": created_jobs,
    }


async def rollout_action(
    *,
    rollout_number: str,
    action: str,
):
    pg = await current_pg()
    rollout = await q.get(pg, patch_rollouts, *conds(patch_rollouts, {"rollout_number": rollout_number}))

    if rollout is None:
        raise HTTPException(
            status_code=404,
            detail="Patch rollout not found",
        )

    now = datetime.now(UTC)

    if action == "start":
        if rollout["state"] != "draft":
            raise HTTPException(
                status_code=409,
                detail="Only draft rollout can be started",
            )

        first_ring = rollout["ring_keys"][0]

        await _start_ring(
            rollout,
            first_ring,
        )

    elif action == "promote":
        if rollout["state"] not in {
            "running",
            "paused",
        }:
            raise HTTPException(
                status_code=409,
                detail="Rollout cannot be promoted in current state",
            )

        current = rollout.get(
            "current_ring_key"
        )

        if current not in rollout["ring_keys"]:
            raise HTTPException(
                status_code=409,
                detail="Current ring is invalid",
            )

        current_index = rollout["ring_keys"].index(
            current
        )

        if current_index >= len(
            rollout["ring_keys"]
        ) - 1:
            await q.update_one(pg, patch_rollouts, *conds(patch_rollouts, {"_id": rollout["_id"]}), **update_args(patch_rollouts, {
                    "$set": {
                        "state": "completed",
                        "updated_at": now,
                    }
                }))
        else:
            next_ring = rollout["ring_keys"][
                current_index + 1
            ]

            await _start_ring(
                rollout,
                next_ring,
            )

    elif action == "pause":
        await q.update_one(pg, patch_rollouts, *conds(patch_rollouts, {"_id": rollout["_id"]}), **update_args(patch_rollouts, {
                "$set": {
                    "state": "paused",
                    "updated_at": now,
                }
            }))

    elif action == "resume":
        await q.update_one(pg, patch_rollouts, *conds(patch_rollouts, {"_id": rollout["_id"]}), **update_args(patch_rollouts, {
                "$set": {
                    "state": "running",
                    "updated_at": now,
                }
            }))

    elif action == "cancel":
        await q.update_one(pg, patch_rollouts, *conds(patch_rollouts, {"_id": rollout["_id"]}), **update_args(patch_rollouts, {
                "$set": {
                    "state": "cancelled",
                    "updated_at": now,
                }
            }))

    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported rollout action",
        )

    return serialize(
        await q.get(pg, patch_rollouts, *conds(patch_rollouts, {"_id": rollout["_id"]}))
    ) or {}


async def auto_promote_rollouts():
    pg = await current_pg()
    rollouts = await q.find(pg, patch_rollouts, *conds(patch_rollouts, {"state": "running"}), limit=5000)

    promoted = 0

    for rollout in rollouts:
        current_key = rollout.get(
            "current_ring_key"
        )

        if not current_key:
            continue

        ring = await q.get(pg, patch_rings, *conds(patch_rings, {
                "key": current_key,
                "active": True,
            }))

        if not ring or not ring.get(
            "auto_promote",
            False,
        ):
            continue

        jobs = await q.find(pg, patch_jobs, *conds(patch_jobs, {
                "rollout_number":
                    rollout["rollout_number"],
                "ring_key":
                    current_key,
            }), limit=20000)

        if not jobs:
            continue

        if any(
            job.get("execution_state") in {
                "pending_approval",
                "queued",
                "running",
            }
            for job in jobs
        ):
            continue

        if any(
            job.get("execution_state") == "failed"
            for job in jobs
        ):
            continue

        started_at = rollout.get(
            "current_ring_started_at"
        )

        delay_hours = int(
            ring.get(
                "delay_hours",
                0,
            )
        )

        if (
            started_at
            and
            datetime.now(UTC)
            <
            started_at
            +
            timedelta(hours=delay_hours)
        ):
            continue

        await rollout_action(
            rollout_number=
                rollout["rollout_number"],
            action=
                "promote",
        )

        promoted += 1

    return promoted

