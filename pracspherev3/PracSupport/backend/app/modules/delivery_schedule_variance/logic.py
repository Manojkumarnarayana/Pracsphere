from __future__ import annotations

from datetime import date


def evaluate_schedule_variance(
    *,
    planned_start: date,
    planned_end: date,
    actual_start: date | None,
    forecast_end: date,
) -> dict:
    planned_duration = max(
        0,
        (planned_end - planned_start).days,
    )

    start_variance_days = (
        0
        if actual_start is None
        else (actual_start - planned_start).days
    )

    end_variance_days = (
        forecast_end - planned_end
    ).days

    return {
        "planned_duration_days": planned_duration,
        "start_variance_days": start_variance_days,
        "end_variance_days": end_variance_days,
        "schedule_at_risk": end_variance_days > 0,
        "automatic_rebaseline": False,
        "automatic_date_change": False,
    }
