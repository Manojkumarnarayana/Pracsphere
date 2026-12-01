from __future__ import annotations

def evaluate(*, rules_evaluated: int = 0, matched_rules: int = 0, proposed_actions: int = 0, blocked_actions: int = 0, approval_required_actions: int = 0, simulation_errors: int = 0) -> dict:
    match_rate = 0.0 if rules_evaluated == 0 else min(100.0, matched_rules / rules_evaluated * 100.0)
    blocked_rate = 0.0 if proposed_actions == 0 else min(100.0, blocked_actions / proposed_actions * 100.0)
    approval_rate = 0.0 if proposed_actions == 0 else min(100.0, approval_required_actions / proposed_actions * 100.0)
    confidence = max(0.0, 100.0 - min(60.0, simulation_errors * 20.0) - blocked_rate * 0.40)
    return {"rule_match_rate_percent": round(match_rate, 2), "blocked_action_percent": round(blocked_rate, 2), "approval_required_percent": round(approval_rate, 2), "simulation_confidence_score": round(confidence, 2), "simulation_only": True, "executes_real_actions": False, "human_review_required": True}
