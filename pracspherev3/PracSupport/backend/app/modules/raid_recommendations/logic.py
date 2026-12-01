from __future__ import annotations

def evaluate(*, risks_open: int = 0, assumptions_open: int = 0, issues_open: int = 0, dependencies_open: int = 0, critical_items: int = 0, overdue_actions: int = 0) -> dict:
    total = risks_open + assumptions_open + issues_open + dependencies_open
    pressure = min(100.0, total * 1.5 + critical_items * 10.0 + overdue_actions * 6.0)
    priority = "LOW" if pressure < 25 else "MEDIUM" if pressure < 50 else "HIGH" if pressure < 75 else "CRITICAL"
    return {"raid_pressure_score": round(pressure, 2), "recommendation_priority": priority, "automatic_risk_acceptance": False, "automatic_issue_closure": False, "automatic_dependency_resolution": False, "human_decision_required": True}
