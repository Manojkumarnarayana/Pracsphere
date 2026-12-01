from __future__ import annotations

def evaluate(*, benefits_total: int = 0, benefits_achieved: int = 0, benefits_at_risk: int = 0, benefits_overdue: int = 0, planned_value: float = 0, realized_value: float = 0) -> dict:
    count_realization = 100.0 if benefits_total <= 0 else min(100.0, benefits_achieved / max(benefits_total, 1) * 100.0)
    value_realization = 100.0 if planned_value <= 0 else min(150.0, realized_value / max(planned_value, 0.000001) * 100.0)
    pressure = min(100.0, benefits_at_risk * 10.0 + benefits_overdue * 12.0)
    score = max(0.0, min(100.0, count_realization * 0.45 + min(100.0, value_realization) * 0.55 - pressure * 0.35))
    return {"benefits_realization_percent": round(score, 2), "count_realization_percent": round(count_realization, 2), "value_realization_percent": round(value_realization, 2), "tracking_is_advisory": True, "automatic_benefit_claim": False, "automatic_financial_posting": False, "accounting_source_of_truth": "PracSync"}
