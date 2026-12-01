from __future__ import annotations

def evaluate(*, objective_count: int = 0, metric_count: int = 0, checkpoint_count: int = 0, owner_present: bool = True, approved_by_human: bool = False, review_due: bool = False) -> dict:
    checks = {"objectives": objective_count > 0, "metrics": metric_count > 0, "checkpoints": checkpoint_count > 0, "owner": owner_present}
    completeness = sum(checks.values()) / len(checks) * 100.0
    return {"checks": checks, "quality_plan_completeness_percent": round(completeness,2), "human_approval_present": approved_by_human, "review_due": review_due, "attention_required": review_due or completeness < 100, "automatic_plan_approval": False, "human_governance_required": True}
