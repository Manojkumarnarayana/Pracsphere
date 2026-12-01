from collections import defaultdict
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.routing_simulation import support_agent_capacity, support_agent_skills, support_shift_assignments
from app.db.tables.problem_mi import service_portfolio_items
from app.modules.devops.service import serialize
from app.db.compat import dict_conds
from app.db.tables.staffing_governance import support_shift_templates
from app.db.tables.support_workforce import support_workforce_routing_decisions, support_workload_snapshots


async def upsert_shift(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, support_shift_templates, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, support_shift_templates, support_shift_templates.c.key == key)
    ) or {}


async def upsert_assignment(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    shift_key = payload.shift_key.upper()

    await q.upsert(pg, support_shift_assignments, match={"user_id": payload.user_id, "shift_key": shift_key}, set_={
                **payload.model_dump(),
                "shift_key": shift_key,
                "region_key": payload.region_key.upper() if payload.region_key else None,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, support_shift_assignments, support_shift_assignments.c.user_id == payload.user_id,
                    support_shift_assignments.c.shift_key == shift_key)
    ) or {}


async def upsert_capacity(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, support_agent_capacity, match={"user_id": payload.user_id}, set_={
                **payload.model_dump(),
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, support_agent_capacity, support_agent_capacity.c.user_id == payload.user_id)
    ) or {}


def _shift_open(shift, now_utc):
    local = now_utc.astimezone(
        ZoneInfo(
            shift["timezone"]
        )
    )

    if local.weekday() not in shift.get("days_of_week", [0, 1, 2, 3, 4]):
        return False

    start = int(shift["start_hour"])
    end = int(shift["end_hour"])
    hour = local.hour

    if start == end:
        return True

    if start < end:
        return start <= hour < end

    return hour >= start or hour < end


async def _active_agents():
    pg = await current_pg()
    now = datetime.now(UTC)

    assignments = await q.find(pg, support_shift_assignments, support_shift_assignments.c.active == True, limit=100000)

    if not assignments:
        return set()

    shift_keys = sorted(
        {
            row["shift_key"]
            for row in assignments
        }
    )

    shifts = await q.find(pg, support_shift_templates, *dict_conds(support_shift_templates, {
            "key": {"$in": shift_keys},
            "active": True,
        }), limit=10000)

    open_shift_keys = {
        shift["key"]
        for shift in shifts
        if _shift_open(shift, now)
    }

    return {
        str(row["user_id"])
        for row in assignments
        if row["shift_key"] in open_shift_keys
    }


async def route_case(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    required = [
        value.upper()
        for value in payload.required_skills
    ]

    skill_rows = await q.find(pg, support_agent_skills, support_agent_skills.c.skill_key.in_(required),
                              support_agent_skills.c.active == True,
                              support_agent_skills.c.proficiency >= payload.minimum_proficiency, limit=100000)

    skills_by_user = defaultdict(dict)

    for row in skill_rows:
        skills_by_user[str(row["user_id"])][row["skill_key"]] = row

    active_agents = await _active_agents()

    capacity_rows = await q.find(pg, support_agent_capacity, support_agent_capacity.c.available == True, limit=100000)

    capacity_by_user = {
        str(row["user_id"]): row
        for row in capacity_rows
    }

    service_owner = None

    if payload.service_key:
        service = await q.get(
            await current_pg(),
            service_portfolio_items,
            service_portfolio_items.c.key == payload.service_key.upper(),
            service_portfolio_items.c.active.is_(True),
        )

        if service and service.get("owner_user_id"):
            service_owner = str(service["owner_user_id"])

    candidates = []

    for user_id, skill_map in skills_by_user.items():
        if active_agents and user_id not in active_agents:
            continue

        capacity = capacity_by_user.get(user_id)

        if capacity is None:
            continue

        maximum = int(capacity.get("maximum_concurrency", 1))
        workload = int(capacity.get("current_workload", 0))

        if workload >= maximum:
            continue

        matched = [
            skill
            for skill in required
            if skill in skill_map
        ]

        coverage = len(matched) / len(required) * 100

        proficiency = (
            sum(
                int(skill_map[skill].get("proficiency", 0))
                for skill in matched
            )
            /
            len(matched)
            if matched
            else 0
        )

        utilization = workload / maximum
        capacity_score = max(0.0, (1.0 - utilization) * 25)
        owner_bonus = 10 if service_owner == user_id else 0

        score = (
            coverage * 0.55
            +
            proficiency * 6
            +
            capacity_score
            +
            owner_bonus
        )

        candidates.append(
            {
                "user_id": user_id,
                "matched_skills": matched,
                "coverage_percent": round(coverage, 2),
                "average_proficiency": round(proficiency, 2),
                "current_workload": workload,
                "maximum_concurrency": maximum,
                "utilization_percent": round(utilization * 100, 2),
                "service_owner_bonus": owner_bonus,
                "score": round(score, 2),
            }
        )

    candidates.sort(
        key=lambda item: (
            item["score"],
            -item["utilization_percent"],
        ),
        reverse=True,
    )

    selected = candidates[0] if candidates else None

    result = await q.insert(pg, support_workforce_routing_decisions, {
            "case_id": payload.case_id,
            "required_skills": required,
            "minimum_proficiency": payload.minimum_proficiency,
            "service_key": payload.service_key.upper() if payload.service_key else None,
            "selected_user_id": selected["user_id"] if selected else None,
            "candidates": candidates[:25],
            "state": "routed" if selected else "no_capacity",
            "created_by": actor_id,
            "created_at": now,
        })

    if selected:
        await q.update_one(pg, support_agent_capacity, support_agent_capacity.c.user_id == selected["user_id"],
                           inc={"current_workload": 1}, set_={"updated_at": now})

    await q.insert(pg, support_workload_snapshots, {
            "case_id": payload.case_id,
            "selected_user_id": selected["user_id"] if selected else None,
            "candidate_count": len(candidates),
            "created_at": now,
        })

    return {
        "decision_id": str(result["_id"]),
        "state": "routed" if selected else "no_capacity",
        "selected": selected,
        "candidates": candidates[:25],
    }


async def summary():
    pg = await current_pg()
    shifts = await q.find(pg, support_shift_templates, support_shift_templates.c.active == True, order_by=support_shift_templates.c.name.asc(), limit=1000)

    assignments = await q.find(pg, support_shift_assignments, support_shift_assignments.c.active == True, limit=10000)

    capacity = await q.find(pg, support_agent_capacity, order_by=support_agent_capacity.c.current_workload.desc().nulls_last(), limit=10000)

    return {
        "shifts": [serialize(row) or {} for row in shifts],
        "assignments": [serialize(row) or {} for row in assignments],
        "capacity": [serialize(row) or {} for row in capacity],
    }


