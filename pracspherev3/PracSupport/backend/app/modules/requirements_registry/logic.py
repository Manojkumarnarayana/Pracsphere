from __future__ import annotations


def evaluate(
    *,
    requirement_type: str = "business",
    owner_present: bool,
    source_present: bool,
    description_present: bool,
    acceptance_criteria_count: int = 0,
    priority_defined: bool = True,
    approval_state: str = "pending",
) -> dict:
    checks = {
        "owner": owner_present,
        "source": source_present,
        "description": description_present,
        "acceptance_criteria": acceptance_criteria_count > 0,
        "priority": priority_defined,
    }

    completeness = (
        sum(
            1
            for value in checks.values()
            if value
        )
        / len(checks)
        * 100.0
    )

    approved = (
        str(approval_state).lower()
        == "approved"
    )

    return {
        "requirement_type": requirement_type,
        "checks": checks,
        "completeness_score": round(completeness, 2),
        "approval_state": approval_state,
        "ready_for_baseline": completeness == 100 and approved,
        "automatic_requirement_approval": False,
        "automatic_scope_inclusion": False,
    }
