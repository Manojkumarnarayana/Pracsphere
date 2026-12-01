from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import is_object_id, parse_dt
from app.db.engine import current_pg
from app.db.tables.case_intelligence import support_cases
from app.db.compat import conds, order, update_args
from app.db.tables.forecast_accuracy import (
    forecast_accuracy_snapshots,
    staffing_recommendation_reviews,
    staffing_recommendations,
    workforce_forecast_snapshots,
)


async def evaluate_forecast(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.forecast_snapshot_id):
        raise HTTPException(status_code=404, detail="Forecast snapshot not found")

    snapshot = await q.get(pg, workforce_forecast_snapshots, *conds(workforce_forecast_snapshots, {"_id": payload.forecast_snapshot_id}))

    if snapshot is None:
        raise HTTPException(status_code=404, detail="Forecast snapshot not found")

    slots = snapshot.get("slots", [])
    accuracy_rows = []
    absolute_errors = []
    now = datetime.now(UTC)

    for index, slot in enumerate(slots):
        start = parse_dt(slot.get("slot_start"))

        if start is None:
            continue

        if index + 1 < len(slots):
            end = parse_dt(slots[index + 1].get("slot_start"))
        else:
            interval = int(snapshot.get("interval_minutes", 60))
            from datetime import timedelta
            end = start + timedelta(minutes=interval)

        actual = await q.count(pg, support_cases, *conds(support_cases, {
                "created_at": {
                    "$gte": start,
                    "$lt": end,
                }
            }))

        predicted = float(slot.get("expected_arrivals", 0))
        error = abs(predicted - actual)
        absolute_errors.append(error)

        accuracy_rows.append(
            {
                "slot_start": start,
                "predicted_arrivals": predicted,
                "actual_arrivals": actual,
                "absolute_error": round(error, 2),
            }
        )

    mae = (
        sum(absolute_errors) / len(absolute_errors)
        if absolute_errors
        else 0.0
    )

    result = await q.insert(pg, forecast_accuracy_snapshots, {
            "forecast_snapshot_id": payload.forecast_snapshot_id,
            "mae": round(mae, 2),
            "slots": accuracy_rows,
            "created_by": actor_id,
            "created_at": now,
        })

    recommendation = None

    if mae >= 2:
        direction = "increase_buffer" if snapshot.get("coverage_gap_count", 0) else "review_arrival_model"

        rec = await q.insert(pg, staffing_recommendations, {
                "forecast_snapshot_id": payload.forecast_snapshot_id,
                "accuracy_snapshot_id": str(result["_id"]),
                "recommendation_type": direction,
                "reason": (
                    "Forecast mean absolute error is "
                    +
                    str(round(mae, 2))
                ),
                "state": "review_required",
                "created_at": now,
            })

        recommendation = {
            "recommendation_id": str(rec["_id"]),
            "type": direction,
            "state": "review_required",
        }

    return {
        "accuracy_snapshot_id": str(result["_id"]),
        "mae": round(mae, 2),
        "slots": accuracy_rows,
        "staffing_recommendation": recommendation,
    }


async def review_recommendation(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.recommendation_id):
        raise HTTPException(status_code=404, detail="Staffing recommendation not found")

    recommendation = await q.get(pg, staffing_recommendations, *conds(staffing_recommendations, {"_id": payload.recommendation_id}))

    if recommendation is None:
        raise HTTPException(status_code=404, detail="Staffing recommendation not found")

    if recommendation.get("state") != "review_required":
        raise HTTPException(status_code=409, detail="Staffing recommendation already reviewed")

    now = datetime.now(UTC)

    await q.update_one(pg, staffing_recommendations, *conds(staffing_recommendations, {"_id": recommendation["_id"]}), **update_args(staffing_recommendations, {
            "$set": {
                "state": payload.decision,
                "review_notes": payload.notes,
                "reviewed_by": actor_id,
                "reviewed_at": now,
            }
        }))

    result = await q.insert(pg, staffing_recommendation_reviews, {
            "recommendation_id": payload.recommendation_id,
            "decision": payload.decision,
            "notes": payload.notes,
            "reviewed_by": actor_id,
            "created_at": now,
        })

    return {
        "review_id": str(result["_id"]),
        "recommendation_id": payload.recommendation_id,
        "state": payload.decision,
    }


async def summary():
    pg = await current_pg()
    accuracy = await q.find(pg, forecast_accuracy_snapshots, *conds(forecast_accuracy_snapshots, {}), order_by=order(forecast_accuracy_snapshots, [("created_at", -1)]), limit=100)

    recommendations = await q.find(pg, staffing_recommendations, *conds(staffing_recommendations, {}), order_by=order(staffing_recommendations, [("created_at", -1)]), limit=200)

    return {
        "accuracy": [serialize(row) or {} for row in accuracy],
        "recommendations": [serialize(row) or {} for row in recommendations],
    }

