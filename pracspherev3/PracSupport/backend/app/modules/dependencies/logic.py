from __future__ import annotations


CRITICALITY = {"low": 1, "medium": 2, "high": 3, "critical": 4}


def evaluate(*, days_until_required: int, days_overdue: int = 0, criticality: str = "medium", blocked: bool = False, cross_project: bool = False, external: bool = False) -> dict:
    weight = CRITICALITY.get(criticality.lower(), 2)
    score = min(100, weight * 17 + min(days_overdue, 30) * 2 + (22 if blocked else 0) + (12 if cross_project else 0) + (8 if external else 0) + (8 if days_until_required <= 3 else 0))
    classification = "CRITICAL" if score >= 80 else "HIGH" if score >= 60 else "MEDIUM" if score >= 35 else "LOW"
    return {
        "dependency_risk_score": round(score, 2),
        "classification": classification,
        "at_risk": classification in {"HIGH", "CRITICAL"},
        "automatic_dependency_status_change": False,
        "automatic_delivery_date_change": False,
    }
