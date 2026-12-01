from __future__ import annotations

def evaluate(*, criteria_total: int = 0, criteria_met: int = 0, blockers: int = 0, required_approvals: int = 0, approvals_received: int = 0, overdue_days: float = 0) -> dict:
    criteria_percent = 100.0 if criteria_total == 0 else min(100.0, criteria_met / criteria_total * 100.0)
    approval_percent = 100.0 if required_approvals == 0 else min(100.0, approvals_received / required_approvals * 100.0)
    risk = min(100.0, blockers * 20.0 + min(40.0, overdue_days * 3.0) + (100.0 - criteria_percent) * 0.25 + (100.0 - approval_percent) * 0.20)
    ready = criteria_percent >= 100.0 and approval_percent >= 100.0 and blockers == 0 and overdue_days <= 0
    return {"criteria_completion_percent": round(criteria_percent, 2), "approval_completion_percent": round(approval_percent, 2), "gate_risk_score": round(risk, 2), "gate_ready_signal": ready, "automatic_gate_pass": False, "automatic_stage_transition": False, "human_approval_required": True, "advisory_only": True}
