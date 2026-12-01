from __future__ import annotations

def evaluate(*, required_review_count: int = 0, completed_review_count: int = 0, finding_count: int = 0, critical_finding_count: int = 0, overdue_action_count: int = 0, evidence_count: int = 0) -> dict:
    completion = 100.0 if required_review_count == 0 else min(100.0, completed_review_count / required_review_count * 100.0)
    score = max(0.0, min(100.0, completion - critical_finding_count*20 - overdue_action_count*5 + min(evidence_count,5)*2))
    return {"review_completion_percent": round(completion,2), "review_quality_score": round(score,2), "finding_count": finding_count, "critical_finding_count": critical_finding_count, "overdue_action_count": overdue_action_count, "acceptance_recommended": completion == 100 and critical_finding_count == 0 and overdue_action_count == 0, "automatic_deliverable_acceptance": False}
