from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.customer_incident_comms import major_customer_incidents
from app.db.tables.customer_outcomes import customer_health_explanations, customer_health_fusion_snapshots, customer_health_trends, customer_milestones, customer_objectives, customer_outcome_scores, customer_risk_signals, customer_success_action_plans, ebr_presentation_packs
from app.db.tables.case_intelligence import support_cases


def _score(row: dict, key: str, default: float = 50) -> float:
    """A score column is NULL when it was never recorded."""
    value = row.get(key)
    return default if value is None else value


async def create_objective(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    result = await q.insert(pg, customer_objectives, {
            **payload.model_dump(),
            "customer_key": payload.customer_key.upper(),
            "state": "active",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    return {
        "objective_id": str(result["_id"]),
        "state": "active",
    }


async def create_milestone(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.objective_id):
        raise HTTPException(status_code=404, detail="Customer objective not found")

    objective = await q.get(pg, customer_objectives, customer_objectives.c.id == str(payload.objective_id))

    if objective is None:
        raise HTTPException(status_code=404, detail="Customer objective not found")

    now = datetime.now(UTC)

    result = await q.insert(pg, customer_milestones, {
            **payload.model_dump(),
            "state": "completed" if payload.progress_percent >= 100 else "active",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    return {
        "milestone_id": str(result["_id"]),
    }


async def score_customer(payload, actor_id: str):
    pg = await current_pg()
    customer_key = payload.customer_key.upper()

    objectives = await q.find(pg, customer_objectives, customer_objectives.c.customer_key == customer_key, customer_objectives.c.state == "active", limit=10000)

    scored = []

    for objective in objectives:
        objective_id = str(objective["_id"])

        milestones = await q.find(pg, customer_milestones, customer_milestones.c.objective_id == objective_id, limit=10000)

        total_weight = sum(
            float(row.get("weight", 1))
            for row in milestones
        )

        weighted = sum(
            float(row.get("weight", 1))
            *
            float(row.get("progress_percent", 0))
            for row in milestones
        )

        score = weighted / total_weight if total_weight else 0.0

        scored.append(
            {
                "objective_id": objective_id,
                "title": objective["title"],
                "score": round(score, 2),
                "target_score": objective.get("target_score", 100),
                "milestone_count": len(milestones),
            }
        )

    overall = (
        sum(item["score"] for item in scored) / len(scored)
        if scored
        else 0.0
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, customer_outcome_scores, {
            "customer_key": customer_key,
            "overall_score": round(overall, 2),
            "objectives": scored,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "score_id": str(result["_id"]),
        "customer_key": customer_key,
        "overall_score": round(overall, 2),
        "objectives": scored,
    }


async def health_explainability(customer_key: str, actor_id: str):
    pg = await current_pg()
    customer_key = customer_key.upper()

    current = await q.get(pg, customer_health_fusion_snapshots, customer_health_fusion_snapshots.c.customer_key == customer_key, order_by=customer_health_fusion_snapshots.c.created_at.desc().nulls_last())

    if current is None:
        raise HTTPException(
            status_code=404,
            detail="Customer health snapshot not found",
        )

    history = await q.find(pg, customer_health_fusion_snapshots, customer_health_fusion_snapshots.c.customer_key == customer_key, order_by=customer_health_fusion_snapshots.c.created_at.desc().nulls_last(), limit=12)

    components = {
        "adoption": float(_score(current, "adoption_score")),
        "support_risk": float(_score(current, "support_risk_score")),
        "sentiment": float(_score(current, "sentiment_score")),
        "renewal_risk": float(_score(current, "renewal_risk_score")),
    }

    drivers = sorted(
        [
            {
                "driver": key,
                "risk_contribution": (
                    100 - value
                    if key in {"adoption", "sentiment"}
                    else value
                ),
            }
            for key, value in components.items()
        ],
        key=lambda item: item["risk_contribution"],
        reverse=True,
    )

    scores = [
        float(row.get("health_score", 0))
        for row in reversed(history)
    ]

    trend_delta = (
        scores[-1] - scores[0]
        if len(scores) >= 2
        else 0.0
    )

    trend = (
        "improving"
        if trend_delta >= 5
        else "declining"
        if trend_delta <= -5
        else "stable"
    )

    churn_score = min(
        100.0,
        max(
            0.0,
            (
                float(_score(current, "support_risk_score")) * 0.4
                +
                float(_score(current, "renewal_risk_score")) * 0.4
                +
                (100 - float(_score(current, "sentiment_score"))) * 0.2
            ),
        ),
    )

    expansion_score = min(
        100.0,
        max(
            0.0,
            (
                float(_score(current, "adoption_score")) * 0.5
                +
                float(_score(current, "health_score")) * 0.35
                +
                float(_score(current, "sentiment_score")) * 0.15
            ),
        ),
    )

    now = datetime.now(UTC)

    explanation = await q.insert(pg, customer_health_explanations, {
            "customer_key": customer_key,
            "health_snapshot_id": str(current["_id"]),
            "drivers": drivers,
            "trend": trend,
            "trend_delta": round(trend_delta, 2),
            "created_by": actor_id,
            "created_at": now,
        })

    await q.insert(pg, customer_health_trends, {
            "customer_key": customer_key,
            "health_snapshot_id": str(current["_id"]),
            "scores": scores,
            "trend": trend,
            "trend_delta": round(trend_delta, 2),
            "created_at": now,
        })

    await q.insert(pg, customer_risk_signals, {
            "customer_key": customer_key,
            "health_snapshot_id": str(current["_id"]),
            "churn_score": round(churn_score, 2),
            "expansion_score": round(expansion_score, 2),
            "state": "review_required",
            "created_at": now,
        })

    return {
        "explanation_id": str(explanation["_id"]),
        "customer_key": customer_key,
        "health_score": current.get("health_score"),
        "drivers": drivers,
        "trend": trend,
        "trend_delta": round(trend_delta, 2),
        "churn_score": round(churn_score, 2),
        "expansion_score": round(expansion_score, 2),
    }


async def build_ebr_pack(payload, actor_id: str):
    pg = await current_pg()
    customer_key = payload.customer_key.upper()

    health = await q.get(pg, customer_health_fusion_snapshots, customer_health_fusion_snapshots.c.customer_key == customer_key, order_by=customer_health_fusion_snapshots.c.created_at.desc().nulls_last())

    outcome = await q.get(pg, customer_outcome_scores, customer_outcome_scores.c.customer_key == customer_key, order_by=customer_outcome_scores.c.created_at.desc().nulls_last())

    major_incidents = await q.find(pg, major_customer_incidents, major_customer_incidents.c.customer_key == customer_key, order_by=major_customer_incidents.c.created_at.desc().nulls_last(), limit=50)

    open_cases = await q.count(pg, support_cases, support_cases.c.customer_key == customer_key, support_cases.c.state.not_in(["resolved", "closed"]))

    success_plans = await q.find(pg, customer_success_action_plans, customer_success_action_plans.c.customer_key == customer_key, customer_success_action_plans.c.state == "active", limit=100)

    now = datetime.now(UTC)

    pack = {
        "customer_key": customer_key,
        "period_label": payload.period_label,
        "executive_summary": {
            "health_score": health.get("health_score") if health else None,
            "outcome_score": outcome.get("overall_score") if outcome else None,
            "open_cases": open_cases,
            "major_incident_count": len(major_incidents),
            "active_success_plan_count": len(success_plans),
        },
        "health": serialize(health) if health else None,
        "outcomes": serialize(outcome) if outcome else None,
        "major_incidents": [serialize(row) or {} for row in major_incidents],
        "success_plans": [serialize(row) or {} for row in success_plans],
        "created_by": actor_id,
        "created_at": now,
    }

    result = await q.insert(pg, ebr_presentation_packs, pack)

    return {
        "pack_id": str(result["_id"]),
        **pack,
    }


async def summary():
    pg = await current_pg()
    objectives = await q.find(pg, customer_objectives, customer_objectives.c.state == "active", order_by=customer_objectives.c.created_at.desc().nulls_last(), limit=200)

    risks = await q.find(pg, customer_risk_signals, order_by=customer_risk_signals.c.created_at.desc().nulls_last(), limit=200)

    packs = await q.find(pg, ebr_presentation_packs, order_by=ebr_presentation_packs.c.created_at.desc().nulls_last(), limit=100)

    return {
        "objectives": [serialize(row) or {} for row in objectives],
        "risk_signals": [serialize(row) or {} for row in risks],
        "ebr_packs": [serialize(row) or {} for row in packs],
    }

