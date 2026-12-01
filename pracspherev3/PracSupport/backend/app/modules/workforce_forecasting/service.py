from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.case_intelligence import support_cases
from app.db.tables.routing_simulation import support_agent_capacity, support_shift_assignments
from app.db.tables.workforce_forecasting import workforce_coverage_gaps, workforce_forecast_profiles
from app.db.tables.forecast_accuracy import workforce_forecast_snapshots


async def upsert_profile(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, workforce_forecast_profiles, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, workforce_forecast_profiles, workforce_forecast_profiles.c.key == key)
    ) or {}


async def _capacity_for_region(region_key: str | None):
    pg = await current_pg()
    conditions = [support_shift_assignments.c.active == True]

    if region_key:
        conditions.append(support_shift_assignments.c.region_key == region_key.upper())

    assignments = await q.find(pg, support_shift_assignments, *conditions, limit=100000)

    users = sorted(
        {
            str(row["user_id"])
            for row in assignments
        }
    )

    if not users:
        return []

    rows = await q.find(pg, support_agent_capacity, support_agent_capacity.c.user_id.in_(users),
                        support_agent_capacity.c.available == True, limit=100000)

    return rows


async def forecast(payload, actor_id: str):
    pg = await current_pg()
    profile = await q.get(pg, workforce_forecast_profiles, workforce_forecast_profiles.c.key == payload.profile_key.upper(), workforce_forecast_profiles.c.active == True)

    if profile is None:
        raise HTTPException(
            status_code=404,
            detail="Workforce forecast profile not found",
        )

    now = datetime.now(UTC)
    interval = int(profile["interval_minutes"])
    steps = max(
        1,
        int(
            payload.horizon_hours * 60 / interval
        ),
    )

    capacity_rows = await _capacity_for_region(
        payload.region_key,
    )

    total_capacity = sum(
        int(row.get("maximum_concurrency", 0))
        for row in capacity_rows
    )

    current_workload = sum(
        int(row.get("current_workload", 0))
        for row in capacity_rows
    )

    recent_cutoff = now - timedelta(hours=24)

    recent_cases = await q.count(pg, support_cases, support_cases.c.created_at >= recent_cutoff)

    hourly_arrival_rate = recent_cases / 24.0

    snapshots = []
    gaps = []

    for index in range(steps):
        slot_start = now + timedelta(
            minutes=index * interval
        )

        expected_arrivals = hourly_arrival_rate * (
            interval / 60.0
        )

        projected_workload = max(
            0.0,
            current_workload
            +
            expected_arrivals * (index + 1)
            -
            total_capacity * 0.35 * index,
        )

        utilization = (
            projected_workload
            /
            total_capacity
            *
            100
            if total_capacity
            else 100.0
        )

        required_capacity = (
            projected_workload
            /
            (
                float(
                    profile["target_utilization_percent"]
                )
                /
                100.0
            )
            if profile["target_utilization_percent"]
            else projected_workload
        )

        gap = max(
            0.0,
            required_capacity - total_capacity,
        )

        slot = {
            "slot_start": slot_start,
            "expected_arrivals": round(
                expected_arrivals,
                2,
            ),
            "projected_workload": round(
                projected_workload,
                2,
            ),
            "available_capacity": total_capacity,
            "projected_utilization_percent": round(
                utilization,
                2,
            ),
            "coverage_gap": round(
                gap,
                2,
            ),
        }

        snapshots.append(slot)

        if (
            gap > 0
            or
            len(capacity_rows) < int(profile["minimum_agents"])
        ):
            gaps.append(slot)

    result = await q.insert(pg, workforce_forecast_snapshots, {
            "profile_key": profile["key"],
            "region_key": payload.region_key.upper() if payload.region_key else None,
            "horizon_hours": payload.horizon_hours,
            "interval_minutes": interval,
            "slots": snapshots,
            "coverage_gap_count": len(gaps),
            "created_by": actor_id,
            "created_at": now,
        })

    snapshot_id = str(result["_id"])

    for gap in gaps:
        await q.insert(pg, workforce_coverage_gaps, {
                "forecast_snapshot_id": snapshot_id,
                "profile_key": profile["key"],
                "region_key": payload.region_key.upper() if payload.region_key else None,
                **gap,
                "state": "open",
                "created_at": now,
            })

    return {
        "snapshot_id": snapshot_id,
        "slots": snapshots,
        "coverage_gaps": gaps,
    }


async def summary():
    pg = await current_pg()
    profiles = await q.find(pg, workforce_forecast_profiles, workforce_forecast_profiles.c.active == True, order_by=workforce_forecast_profiles.c.name.asc().nulls_first(), limit=1000)

    snapshots = await q.find(pg, workforce_forecast_snapshots, order_by=workforce_forecast_snapshots.c.created_at.desc().nulls_last(), limit=50)

    gaps = await q.find(pg, workforce_coverage_gaps, workforce_coverage_gaps.c.state == "open", order_by=workforce_coverage_gaps.c.slot_start.asc().nulls_first(), limit=500)

    return {
        "profiles": [serialize(row) or {} for row in profiles],
        "snapshots": [serialize(row) or {} for row in snapshots],
        "coverage_gaps": [serialize(row) or {} for row in gaps],
    }

