from __future__ import annotations

def evaluate(*, total_stories: int = 0, completed_stories: int = 0, blocked_stories: int = 0, acceptance_ready_stories: int = 0, blocked_dependencies: int = 0, overdue_stories: int = 0) -> dict:
    denominator = max(total_stories, 1)
    completion = 100.0 if total_stories == 0 else min(100.0, completed_stories / denominator * 100.0)
    acceptance_readiness = 100.0 if total_stories == 0 else min(100.0, acceptance_ready_stories / denominator * 100.0)
    risk = min(100.0, blocked_stories / denominator * 100.0 * 0.35 + overdue_stories / denominator * 100.0 * 0.30 + min(100.0, blocked_dependencies * 15.0) * 0.35)
    classification = "READY" if completion >= 90 and acceptance_readiness >= 90 and risk < 20 else "ON_TRACK" if risk < 35 else "WATCH" if risk < 60 else "AT_RISK"
    return {"completion_percent": round(completion, 2), "acceptance_readiness_percent": round(acceptance_readiness, 2), "feature_risk_score": round(risk, 2), "classification": classification, "automatic_acceptance": False, "automatic_scope_change": False, "advisory_only": True}
