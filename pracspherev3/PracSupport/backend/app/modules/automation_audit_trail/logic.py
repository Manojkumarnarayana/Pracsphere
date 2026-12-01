from __future__ import annotations

def evaluate(*, events_total: int = 0, successful_actions: int = 0, failed_actions: int = 0, blocked_actions: int = 0, manual_overrides: int = 0, unauthorized_attempts: int = 0) -> dict:
    denominator = max(events_total, 1)
    success_percent = min(100.0, successful_actions / denominator * 100.0)
    exception_percent = min(100.0, (failed_actions + blocked_actions + manual_overrides + unauthorized_attempts) / denominator * 100.0)
    control_risk = min(100.0, exception_percent * 0.55 + min(100.0, unauthorized_attempts * 25.0) * 0.45)
    classification = "HEALTHY" if control_risk < 20 else "WATCH" if control_risk < 45 else "AT_RISK" if control_risk < 70 else "CRITICAL"
    return {"success_percent": round(success_percent, 2), "exception_percent": round(exception_percent, 2), "automation_control_risk_score": round(control_risk, 2), "classification": classification, "audit_log_mutation_allowed": False, "automatic_evidence_deletion": False, "append_only_expected": True, "advisory_only": True}
