from __future__ import annotations

def evaluate(*, completion_percent: float = 0, overdue_days: float = 0, open_blockers: int = 0, incomplete_dependencies: int = 0, acceptance_readiness_percent: float = 0, resource_pressure_score: float = 0) -> dict:
    incompletion = max(0.0, 100.0 - completion_percent)
    acceptance_gap = max(0.0, 100.0 - acceptance_readiness_percent)
    score = min(100.0, incompletion * 0.20 + min(25.0, overdue_days * 2.0) + open_blockers * 8.0 + incomplete_dependencies * 5.0 + acceptance_gap * 0.15 + resource_pressure_score * 0.15)
    band = "LOW" if score < 25 else "MEDIUM" if score < 50 else "HIGH" if score < 75 else "CRITICAL"
    return {"milestone_risk_score": round(score, 2), "risk_band": band, "automatic_milestone_date_change": False, "automatic_acceptance": False, "evidence_required": True, "advisory_only": True}
