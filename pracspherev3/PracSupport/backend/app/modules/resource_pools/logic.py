from __future__ import annotations


def evaluate(
    *,
    total_capacity_hours: float,
    allocated_hours: float,
    reserved_hours: float = 0,
    headcount: int = 0,
    active_headcount: int = 0,
) -> dict:
    capacity = max(0.0, float(total_capacity_hours))
    allocated = max(0.0, float(allocated_hours))
    reserved = max(0.0, float(reserved_hours))
    committed = allocated + reserved
    available = capacity - committed

    allocation_percent = (
        committed / capacity * 100.0
        if capacity > 0
        else 0.0
    )

    if available < 0:
        state = "OVERCOMMITTED"
    elif allocation_percent >= 90:
        state = "TIGHT"
    elif allocation_percent >= 70:
        state = "BALANCED"
    else:
        state = "AVAILABLE"

    return {
        "total_capacity_hours": round(capacity, 2),
        "allocated_hours": round(allocated, 2),
        "reserved_hours": round(reserved, 2),
        "available_hours": round(available, 2),
        "allocation_percent": round(allocation_percent, 2),
        "headcount": max(0, int(headcount)),
        "active_headcount": max(0, int(active_headcount)),
        "capacity_state": state,
        "automatic_staffing_change": False,
        "automatic_allocation_change": False,
    }
