from __future__ import annotations
from datetime import date

def evaluate_project_plan(*, plan_key: str, planned_start: date, planned_end: date, owner_present: bool, milestones_present: bool, dependencies_reviewed: bool) -> dict:
    dates_valid = planned_end >= planned_start
    ready = bool(plan_key.strip()) and dates_valid and owner_present and milestones_present and dependencies_reviewed
    return {
        "ready": ready,
        "dates_valid": dates_valid,
        "automatic_plan_activation": False,
        "human_plan_approval_required": True,
    }
