from __future__ import annotations

def evaluate(*, completed_items: int = 0, average_cycle_days: float = 0, median_cycle_days: float = 0, p85_cycle_days: float = 0, target_cycle_days: float = 0, blocked_time_percent: float = 0) -> dict:
    target = target_cycle_days if target_cycle_days > 0 else max(median_cycle_days, 1.0)
    target_variance = (average_cycle_days - target) / target * 100.0
    tail_penalty = max(0.0, p85_cycle_days - target) / target * 100.0
    performance = max(0.0, 100.0 - min(100.0, max(0.0, target_variance) * 0.55 + min(100.0, tail_penalty) * 0.25 + blocked_time_percent * 0.20))
    classification = "HEALTHY" if performance >= 80 else "WATCH" if performance >= 60 else "AT_RISK"
    return {"target_variance_percent": round(target_variance, 2), "cycle_time_performance_score": round(performance, 2), "completed_items": completed_items, "classification": classification, "automatic_workflow_change": False, "advisory_only": True}
