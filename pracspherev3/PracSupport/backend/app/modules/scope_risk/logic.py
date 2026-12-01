from __future__ import annotations

def evaluate(*, unapproved_requirements: int = 0, open_change_requests: int = 0, scope_creep_items: int = 0, baseline_deltas: int = 0, impacted_deliverables: int = 0, impact_score: float = 0) -> dict:
    score = min(100.0, unapproved_requirements * 8.0 + open_change_requests * 5.0 + scope_creep_items * 12.0 + baseline_deltas * 10.0 + impacted_deliverables * 4.0 + impact_score * 0.25)
    band = "LOW" if score < 25 else "MEDIUM" if score < 50 else "HIGH" if score < 75 else "CRITICAL"
    return {"scope_risk_score": round(score, 2), "risk_band": band, "scope_creep_advisory_only": True, "automatic_scope_change": False, "automatic_baseline_change": False, "human_approval_required": True}
