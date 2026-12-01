from __future__ import annotations

def evaluate(*, outcomes_total: int = 0, outcomes_met: int = 0, outcomes_partially_met: int = 0, outcomes_missed: int = 0, evidence_coverage_percent: float = 0, measurement_confidence_percent: float = 0) -> dict:
    denominator = max(outcomes_total, 1)
    attainment = 100.0 if outcomes_total <= 0 else min(100.0, (outcomes_met + outcomes_partially_met * 0.5) / denominator * 100.0)
    score = max(0.0, min(100.0, attainment * 0.55 + evidence_coverage_percent * 0.25 + measurement_confidence_percent * 0.20 - min(30.0, outcomes_missed * 5.0)))
    return {"outcome_effectiveness_percent": round(score, 2), "outcome_attainment_percent": round(attainment, 2), "measurement_is_advisory": True, "automatic_outcome_acceptance": False, "human_validation_required": True}
