def score_maintenance_risk(*, affected_service_count: int, customer_impact_percent: float, redundancy_percent: float, duration_minutes: int, conflict_count: int) -> dict:
    score = min(100.0,
        min(30.0, max(0, int(affected_service_count)) * 5.0)
        + min(30.0, max(0.0, float(customer_impact_percent)) * 0.3)
        + max(0.0, 20.0 - min(20.0, max(0.0, float(redundancy_percent)) * 0.2))
        + min(10.0, max(0, int(duration_minutes)) / 60.0 * 2.0)
        + min(10.0, max(0, int(conflict_count)) * 5.0))
    return {"risk_score": round(score, 2), "classification": "HIGH" if score >= 70 else ("MEDIUM" if score >= 40 else "LOW"), "automatic_reschedule": False, "approval_required": score >= 40}
