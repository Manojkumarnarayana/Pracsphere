from collections import defaultdict
from datetime import UTC, datetime

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.problem_mi import service_portfolio_items
from app.modules.devops.service import serialize
from app.db.tables.support_skills import support_skill_routing_decisions, support_skills
from app.db.tables.routing_simulation import support_agent_skills


async def upsert_skill(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, support_skills, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, support_skills, support_skills.c.key == key)
    ) or {}


async def upsert_agent_skill(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    skill_key = payload.skill_key.upper()

    await q.upsert(pg, support_agent_skills, match={
            "user_id": payload.user_id,
            "skill_key": skill_key,
        }, set_={
                **payload.model_dump(),
                "skill_key": skill_key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, support_agent_skills, support_agent_skills.c.user_id == payload.user_id, support_agent_skills.c.skill_key == skill_key)
    ) or {}


async def proficiency_route(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    required = [
        value.upper()
        for value in payload.required_skills
    ]

    rows = await q.find(pg, support_agent_skills, support_agent_skills.c.skill_key.in_(required), support_agent_skills.c.active == True, support_agent_skills.c.proficiency >= payload.minimum_proficiency, limit=100000)

    by_user = defaultdict(dict)

    for row in rows:
        by_user[str(row["user_id"])][row["skill_key"]] = row

    service_owner = None

    if payload.service_key:
        service = await q.get(
            await current_pg(),
            service_portfolio_items,
            service_portfolio_items.c.key == payload.service_key.upper(),
            service_portfolio_items.c.active.is_(True),
        )

        if service:
            service_owner = service.get("owner_user_id")

    candidates = []

    for user_id, skills in by_user.items():
        matched = [
            skill
            for skill in required
            if skill in skills
        ]

        coverage = (
            len(matched)
            /
            len(required)
            *
            100
        )

        proficiency = (
            sum(
                int(skills[skill].get("proficiency", 0))
                for skill in matched
            )
            /
            len(matched)
            if matched
            else 0
        )

        certified = sum(
            1
            for skill in matched
            if skills[skill].get("certified")
        )

        owner_bonus = 10 if service_owner and user_id == str(service_owner) else 0

        score = (
            coverage * 0.65
            +
            proficiency * 6
            +
            certified * 2
            +
            owner_bonus
        )

        candidates.append(
            {
                "user_id": user_id,
                "matched_skills": matched,
                "coverage_percent": round(coverage, 2),
                "average_proficiency": round(proficiency, 2),
                "certified_matches": certified,
                "service_owner_bonus": owner_bonus,
                "score": round(score, 2),
            }
        )

    candidates.sort(
        key=lambda item: (
            item["score"],
            item["average_proficiency"],
        ),
        reverse=True,
    )

    selected = candidates[0] if candidates else None

    result = await q.insert(pg, support_skill_routing_decisions, {
            "case_id": payload.case_id,
            "required_skills": required,
            "minimum_proficiency": payload.minimum_proficiency,
            "service_key": payload.service_key.upper() if payload.service_key else None,
            "selected_user_id": selected["user_id"] if selected else None,
            "candidates": candidates[:25],
            "state": "routed" if selected else "no_match",
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "decision_id": str(result["_id"]),
        "state": "routed" if selected else "no_match",
        "selected": selected,
        "candidates": candidates[:25],
    }


async def matrix():
    pg = await current_pg()
    skills = await q.find(pg, support_skills, support_skills.c.active == True, order_by=support_skills.c.name.asc().nulls_first(), limit=10000)

    agents = await q.find(pg, support_agent_skills, support_agent_skills.c.active == True, order_by=support_agent_skills.c.user_id.asc().nulls_first(), limit=100000)

    return {
        "skills": [serialize(row) or {} for row in skills],
        "agent_skills": [serialize(row) or {} for row in agents],
    }

