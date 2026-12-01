from __future__ import annotations


def evaluate(*, action_count: int = 0, completed_action_count: int = 0, overdue_action_count: int = 0, owner_coverage_percent: float = 0, evidence_count: int = 0) -> dict:
    completion = (completed_action_count / action_count * 100.0) if action_count else 0.0
    effectiveness = min(100.0, completion * 0.55 + owner_coverage_percent * 0.25 + (20 if evidence_count > 0 else 0) - min(35, overdue_action_count * 8))
    return {
        "action_count": action_count,
        "completion_percent": round(completion, 2),
        "overdue_action_count": overdue_action_count,
        "owner_coverage_percent": round(owner_coverage_percent, 2),
        "mitigation_effectiveness_score": round(max(0.0, effectiveness), 2),
        "attention_required": overdue_action_count > 0 or owner_coverage_percent < 100,
        "automatic_risk_closure": False,
    }
