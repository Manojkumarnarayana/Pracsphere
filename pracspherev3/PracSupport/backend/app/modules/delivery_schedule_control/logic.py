from __future__ import annotations

def evaluate_schedule_control(*, planned_progress_percent: float, actual_progress_percent: float, forecast_delay_days: int, critical_path_delay_days: int) -> dict:
    planned = max(0.0, min(100.0, float(planned_progress_percent)))
    actual = max(0.0, min(100.0, float(actual_progress_percent)))
    progress_variance = actual - planned
    risk_score = min(
        100.0,
        max(0.0, -progress_variance) * 1.5
        + max(0, int(forecast_delay_days)) * 3.0
        + max(0, int(critical_path_delay_days)) * 4.0,
    )
    return {
        "progress_variance_percent": round(progress_variance, 2),
        "schedule_risk_score": round(risk_score, 2),
        "schedule_at_risk": risk_score >= 40.0,
        "automatic_schedule_change": False,
    }
