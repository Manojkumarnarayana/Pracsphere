from __future__ import annotations

def evaluate(*, schedule_score: float = 0, quality_score: float = 0, acceptance_score: float = 0, customer_satisfaction_score: float = 0, benefits_score: float = 0, handover_score: float = 0, closure_governance_score: float = 0) -> dict:
    score = schedule_score * 0.15 + quality_score * 0.20 + acceptance_score * 0.15 + customer_satisfaction_score * 0.15 + benefits_score * 0.15 + handover_score * 0.10 + closure_governance_score * 0.10
    score = max(0.0, min(100.0, score))
    band = "EXCELLENT" if score >= 85 else "GOOD" if score >= 70 else "WATCH" if score >= 50 else "AT_RISK"
    return {"delivery_effectiveness_score": round(score, 2), "effectiveness_band": band, "score_is_advisory": True, "automatic_project_closure": False, "automatic_reward_or_penalty": False, "human_interpretation_required": True}
