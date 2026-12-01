from __future__ import annotations

def evaluate(*, schedule_variance_percent: float = 0, open_critical_risks: int = 0, overdue_milestones: int = 0, quality_risk_score: float = 0, commercial_risk_score: float = 0, resource_pressure_score: float = 0) -> dict:
    risk = min(100.0, schedule_variance_percent * 0.25 + min(30.0, open_critical_risks * 8.0) + min(20.0, overdue_milestones * 5.0) + quality_risk_score * 0.15 + commercial_risk_score * 0.10 + resource_pressure_score * 0.15)
    rag = "GREEN" if risk < 25 else "AMBER" if risk < 55 else "RED"
    return {"project_health_risk_score": round(risk, 2), "rag": rag, "human_review_required": True, "automatic_status_change": False, "evidence_required": True, "advisory_only": True}
