from __future__ import annotations

def evaluate(*, demand_hours: float = 0, capacity_hours: float = 0, overallocated_people: int = 0, skill_gaps: int = 0, critical_roles_unfilled: int = 0, utilization_percent: float = 0) -> dict:
    gap = max(0.0, demand_hours - capacity_hours)
    gap_percent = 0.0 if demand_hours <= 0 else min(100.0, gap / demand_hours * 100.0)
    score = min(100.0, gap_percent * 0.35 + overallocated_people * 8.0 + skill_gaps * 8.0 + critical_roles_unfilled * 12.0 + max(0.0, utilization_percent - 100.0) * 0.35)
    band = "LOW" if score < 25 else "MEDIUM" if score < 50 else "HIGH" if score < 75 else "CRITICAL"
    return {"resource_risk_score": round(score, 2), "capacity_gap_percent": round(gap_percent, 2), "risk_band": band, "automatic_staffing": False, "automatic_reallocation": False, "human_decision_required": True}
