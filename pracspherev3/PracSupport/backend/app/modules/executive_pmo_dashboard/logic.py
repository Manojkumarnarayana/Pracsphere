from __future__ import annotations

def evaluate(*, at_risk_programs: int = 0, at_risk_portfolios: int = 0, slipping_milestones: int = 0, critical_dependencies: int = 0, capacity_pressure_score: float = 0, client_escalations: int = 0, quality_risk_score: float = 0, commercial_risk_score: float = 0) -> dict:
    structural = min(100.0, at_risk_programs * 12.0 + at_risk_portfolios * 10.0 + slipping_milestones * 4.0 + critical_dependencies * 6.0 + client_escalations * 8.0)
    attention = min(100.0, structural * 0.45 + capacity_pressure_score * 0.20 + quality_risk_score * 0.18 + commercial_risk_score * 0.17)
    health = max(0.0, 100.0 - attention)
    classification = "HEALTHY" if health >= 80 else "WATCH" if health >= 60 else "AT_RISK" if health >= 40 else "CRITICAL"
    return {"executive_pmo_health_score": round(health, 2), "executive_attention_score": round(attention, 2), "classification": classification, "recommended_intervention": attention >= 50, "automatic_intervention": False, "advisory_only": True}
