import math
from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.routing_experiment_governance import routing_experiment_definitions, routing_experiment_promotions, routing_experiment_results, routing_experiment_significance, routing_simulation_policies


def _mean(values):
    return sum(values) / len(values) if values else None


def _variance(values):
    if len(values) < 2:
        return 0.0

    mean = _mean(values)

    return sum(
        (value - mean) ** 2
        for value in values
    ) / (len(values) - 1)


async def evaluate_significance(payload, actor_id: str):
    pg = await current_pg()
    key = payload.experiment_key.upper()

    definition = await q.get(pg, routing_experiment_definitions, routing_experiment_definitions.c.key == key)

    if definition is None:
        raise HTTPException(status_code=404, detail="Routing experiment not found")

    rows = await q.find(pg, routing_experiment_results, routing_experiment_results.c.experiment_key == key, limit=100000)

    groups = {
        "A": [],
        "B": [],
    }

    for row in rows:
        resolution = row.get("resolution_minutes")

        if resolution is not None and row.get("variant") in groups:
            groups[row["variant"]].append(float(resolution))

    count_a = len(groups["A"])
    count_b = len(groups["B"])

    mean_a = _mean(groups["A"])
    mean_b = _mean(groups["B"])

    sufficient = (
        count_a >= payload.minimum_sample_size
        and
        count_b >= payload.minimum_sample_size
    )

    z_score = None
    winner = None

    if sufficient and mean_a is not None and mean_b is not None:
        variance_a = _variance(groups["A"])
        variance_b = _variance(groups["B"])

        standard_error = math.sqrt(
            variance_a / count_a
            +
            variance_b / count_b
        )

        if standard_error > 0:
            z_score = (mean_a - mean_b) / standard_error

        if abs(z_score or 0) >= 1.96:
            winner = "A" if mean_a < mean_b else "B"

    now = datetime.now(UTC)

    result = await q.insert(pg, routing_experiment_significance, {
            "experiment_key": key,
            "minimum_sample_size": payload.minimum_sample_size,
            "count_a": count_a,
            "count_b": count_b,
            "mean_resolution_a": round(mean_a, 2) if mean_a is not None else None,
            "mean_resolution_b": round(mean_b, 2) if mean_b is not None else None,
            "z_score": round(z_score, 4) if z_score is not None else None,
            "statistically_significant": bool(
                sufficient
                and
                z_score is not None
                and
                abs(z_score) >= 1.96
            ),
            "winner_variant": winner,
            "state": "review_required",
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "significance_id": str(result["_id"]),
        "sufficient_sample": sufficient,
        "z_score": round(z_score, 4) if z_score is not None else None,
        "winner_variant": winner,
        "state": "review_required",
    }


async def decide_promotion(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.significance_id):
        raise HTTPException(status_code=404, detail="Routing significance result not found")

    significance = await q.get(pg, routing_experiment_significance, routing_experiment_significance.c.id == str(payload.significance_id))

    if significance is None:
        raise HTTPException(status_code=404, detail="Routing significance result not found")

    if significance.get("state") != "review_required":
        raise HTTPException(status_code=409, detail="Routing significance result already reviewed")

    key = significance["experiment_key"]

    definition = await q.get(pg, routing_experiment_definitions, routing_experiment_definitions.c.key == key)

    if definition is None:
        raise HTTPException(status_code=404, detail="Routing experiment definition not found")

    promoted_policy = None

    if payload.decision == "promote_a":
        promoted_policy = definition["policy_a_key"]

    if payload.decision == "promote_b":
        promoted_policy = definition["policy_b_key"]

    now = datetime.now(UTC)

    promotion = await q.insert(pg, routing_experiment_promotions, {
            "significance_id": payload.significance_id,
            "experiment_key": key,
            "decision": payload.decision,
            "promoted_policy_key": promoted_policy,
            "notes": payload.notes,
            "state": "approved" if promoted_policy else payload.decision,
            "promoted_by": actor_id,
            "created_at": now,
        })

    await q.update_one(pg, routing_experiment_significance, routing_experiment_significance.c.id == str(significance["_id"]), set_={
                "state": "reviewed",
                "reviewed_at": now,
                "reviewed_by": actor_id,
            })

    if promoted_policy:
        await q.update(pg, routing_simulation_policies, set_={
                    "recommended": False,
                })

        await q.update_one(pg, routing_simulation_policies, routing_simulation_policies.c.key == promoted_policy, set_={
                    "recommended": True,
                    "recommended_at": now,
                    "recommended_by": actor_id,
                })

    return {
        "promotion_id": str(promotion["_id"]),
        "promoted_policy_key": promoted_policy,
        "automatic_live_routing_change": False,
    }


async def summary():
    pg = await current_pg()
    significance = await q.find(pg, routing_experiment_significance, order_by=routing_experiment_significance.c.created_at.desc().nulls_last(), limit=100)

    promotions = await q.find(pg, routing_experiment_promotions, order_by=routing_experiment_promotions.c.created_at.desc().nulls_last(), limit=100)

    return {
        "significance": [serialize(row) or {} for row in significance],
        "promotions": [serialize(row) or {} for row in promotions],
    }

