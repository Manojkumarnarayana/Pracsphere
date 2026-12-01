from __future__ import annotations


def evaluate(
    *,
    total_capacity_hours: float = 0,
    allocated_hours: float = 0,
    overallocated_employees: int = 0,
    bench_employees: int = 0,
    open_staffing_requests: int = 0,
    unfilled_fte: float = 0,
    future_capacity_gap_hours: float = 0,
) -> dict:
    capacity = max(
        0.0,
        float(total_capacity_hours),
    )

    allocated = max(
        0.0,
        float(allocated_hours),
    )

    allocation_percent = (
        allocated / capacity * 100.0
        if capacity > 0
        else 0.0
    )

    pressure = (
        max(0, int(overallocated_employees)) * 8
        + max(0, int(open_staffing_requests)) * 4
        + max(0.0, float(unfilled_fte)) * 5
        + max(
            0.0,
            -float(future_capacity_gap_hours),
        ) / 8
    )

    pressure = min(
        100.0,
        pressure,
    )

    health = max(
        0.0,
        100.0 - pressure,
    )

    return {
        "capacity_hours": round(capacity, 2),
        "allocated_hours": round(allocated, 2),
        "allocation_percent": round(allocation_percent, 2),
        "overallocated_employees": max(
            0,
            int(overallocated_employees),
        ),
        "bench_employees": max(
            0,
            int(bench_employees),
        ),
        "open_staffing_requests": max(
            0,
            int(open_staffing_requests),
        ),
        "unfilled_fte": round(
            max(0.0, float(unfilled_fte)),
            2,
        ),
        "future_capacity_gap_hours": round(
            float(future_capacity_gap_hours),
            2,
        ),
        "staffing_pressure_score": round(pressure, 2),
        "staffing_health_score": round(health, 2),
        "classification": (
            "RED"
            if health < 50
            else (
                "AMBER"
                if health < 75
                else "GREEN"
            )
        ),
        "decision_support_only": True,
        "automatic_staffing_change": False,
    }
