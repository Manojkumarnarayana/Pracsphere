from __future__ import annotations

def evaluate(*, rejected_item_count: int = 0, rework_item_count: int = 0, completed_rework_count: int = 0, reopened_rework_count: int = 0, overdue_rework_count: int = 0, rework_effort_hours: float = 0) -> dict:
    completion = 100.0 if rework_item_count == 0 else min(100.0, completed_rework_count / rework_item_count * 100.0)
    pressure = min(100.0, rejected_item_count*8 + reopened_rework_count*15 + overdue_rework_count*12 + min(rework_effort_hours,100)*0.3)
    return {"rework_completion_percent": round(completion,2), "rework_pressure_score": round(pressure,2), "reopened_rework_count": reopened_rework_count, "overdue_rework_count": overdue_rework_count, "rework_effort_hours": round(rework_effort_hours,2), "automatic_rework_closure": False, "automatic_scope_or_date_change": False}
