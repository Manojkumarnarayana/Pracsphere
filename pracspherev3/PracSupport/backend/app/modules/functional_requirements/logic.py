from __future__ import annotations


def evaluate(
    *,
    actor_defined: bool,
    workflow_defined: bool,
    business_rule_count: int = 0,
    acceptance_criteria_count: int = 0,
    edge_case_count: int = 0,
    owner_present: bool,
) -> dict:
    checks = {
        "actor": actor_defined,
        "workflow": workflow_defined,
        "business_rules": business_rule_count > 0,
        "acceptance_criteria": acceptance_criteria_count > 0,
        "edge_cases": edge_case_count > 0,
        "owner": owner_present,
    }

    score = (
        sum(
            1
            for value in checks.values()
            if value
        )
        / len(checks)
        * 100.0
    )

    return {
        "checks": checks,
        "functional_readiness_score": round(score, 2),
        "ready_for_review": score == 100,
        "automatic_functional_approval": False,
    }
