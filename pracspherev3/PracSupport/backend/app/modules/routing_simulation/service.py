from collections import defaultdict
from datetime import UTC, datetime

from fastapi import HTTPException

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.problem_mi import service_portfolio_items
from app.modules.devops.service import serialize
from app.db.tables.routing_simulation import routing_simulation_runs, support_agent_capacity, support_agent_skills, support_shift_assignments
from app.db.tables.routing_experiment_governance import routing_simulation_policies


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    total = (
        payload.skill_weight
        +
        payload.capacity_weight
        +
        payload.ownership_weight
        +
        payload.shift_weight
    )

    if abs(total - 1.0) > 0.0001:
        raise HTTPException(
            status_code=422,
            detail="Routing simulation weights must total 1.0",
        )

    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, routing_simulation_policies, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, routing_simulation_policies, routing_simulation_policies.c.key == key)
    ) or {}


async def simulate(payload, actor_id: str):
    pg = await current_pg()
    policy = await q.get(pg, routing_simulation_policies, routing_simulation_policies.c.key == payload.policy_key.upper(), routing_simulation_policies.c.active == True)

    if policy is None:
        raise HTTPException(
            status_code=404,
            detail="Routing simulation policy not found",
        )

    required = [
        value.upper()
        for value in payload.required_skills
    ]

    skill_rows = await q.find(pg, support_agent_skills, support_agent_skills.c.skill_key.in_(required), support_agent_skills.c.active == True, support_agent_skills.c.proficiency >= payload.minimum_proficiency, limit=100000)

    by_user = defaultdict(dict)

    for row in skill_rows:
        by_user[str(row["user_id"])][row["skill_key"]] = row

    capacity_rows = await q.find(pg, support_agent_capacity, limit=100000)

    capacity = {
        str(row["user_id"]): row
        for row in capacity_rows
    }

    assignments = await q.find(pg, support_shift_assignments, support_shift_assignments.c.active == True, limit=100000)

    shift_users = {
        str(row["user_id"])
        for row in assignments
    }

    owner_user_id = None

    if payload.service_key:
        service = await q.get(
            await current_pg(),
            service_portfolio_items,
            service_portfolio_items.c.key == payload.service_key.upper(),
            service_portfolio_items.c.active.is_(True),
        )

        if service and service.get("owner_user_id"):
            owner_user_id = str(service["owner_user_id"])

    candidates = []

    for user_id, skill_map in by_user.items():
        matched = [
            skill
            for skill in required
            if skill in skill_map
        ]

        skill_score = (
            len(matched) / len(required) * 100
        )

        cap = capacity.get(user_id, {})

        maximum = max(
            1,
            int(cap.get("maximum_concurrency", 1)),
        )

        workload = int(
            cap.get("current_workload", 0)
        )

        capacity_score = max(
            0.0,
            (1.0 - workload / maximum) * 100,
        )

        ownership_score = (
            100.0
            if owner_user_id == user_id
            else 0.0
        )

        shift_score = (
            100.0
            if user_id in shift_users
            else 0.0
        )

        score = (
            skill_score * float(policy["skill_weight"])
            +
            capacity_score * float(policy["capacity_weight"])
            +
            ownership_score * float(policy["ownership_weight"])
            +
            shift_score * float(policy["shift_weight"])
        )

        candidates.append(
            {
                "user_id": user_id,
                "skill_score": round(skill_score, 2),
                "capacity_score": round(capacity_score, 2),
                "ownership_score": ownership_score,
                "shift_score": shift_score,
                "total_score": round(score, 2),
            }
        )

    candidates.sort(
        key=lambda item: item["total_score"],
        reverse=True,
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, routing_simulation_runs, {
            "case_id": payload.case_id,
            "policy_key": policy["key"],
            "required_skills": required,
            "service_key": payload.service_key.upper() if payload.service_key else None,
            "minimum_proficiency": payload.minimum_proficiency,
            "candidates": candidates[:50],
            "winner_user_id": candidates[0]["user_id"] if candidates else None,
            "simulation_only": True,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "simulation_id": str(result["_id"]),
        "simulation_only": True,
        "winner": candidates[0] if candidates else None,
        "candidates": candidates[:50],
    }


async def summary():
    pg = await current_pg()
    policies = await q.find(pg, routing_simulation_policies, routing_simulation_policies.c.active == True, order_by=routing_simulation_policies.c.name.asc().nulls_first(), limit=1000)

    runs = await q.find(pg, routing_simulation_runs, order_by=routing_simulation_runs.c.created_at.desc().nulls_last(), limit=100)

    return {
        "policies": [serialize(row) or {} for row in policies],
        "runs": [serialize(row) or {} for row in runs],
    }

