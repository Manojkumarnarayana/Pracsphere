from __future__ import annotations

def evaluate(*, milestone_count: int = 0, completed_count: int = 0, overdue_count: int = 0, at_risk_count: int = 0, critical_dependency_count: int = 0, average_slippage_days: float = 0) -> dict:
    completion = 100.0 if milestone_count == 0 else min(100.0, completed_count / milestone_count * 100.0)
    risk = min(100.0, overdue_count * 12.0 + at_risk_count * 9.0 + critical_dependency_count * 14.0 + min(40.0, average_slippage_days * 2.0))
    status = "ON_TRACK" if risk < 25 else "WATCH" if risk < 50 else "AT_RISK" if risk < 75 else "CRITICAL"
    return {"completion_percent": round(completion, 2), "milestone_risk_score": round(risk, 2), "status": status, "automatic_milestone_date_change": False, "advisory_only": True}
