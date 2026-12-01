from __future__ import annotations


def evaluate(
    *,
    reason_present: bool,
    requirement_count: int = 0,
    impact_analysis_complete: bool,
    delivery_assessment_complete: bool,
    customer_commitment_impact: bool = False,
    approval_state: str = "pending",
) -> dict:
    requirements = max(
        0,
        int(requirement_count),
    )

    approved = (
        str(approval_state).lower()
        == "approved"
    )

    ready = (
        reason_present
        and requirements > 0
        and impact_analysis_complete
        and delivery_assessment_complete
        and approved
    )

    return {
        "requirement_count": requirements,
        "impact_analysis_complete": impact_analysis_complete,
        "delivery_assessment_complete": delivery_assessment_complete,
        "customer_commitment_impact": customer_commitment_impact,
        "approval_state": approval_state,
        "ready_for_implementation": ready,
        "automatic_change_approval": False,
        "automatic_scope_change": False,
        "automatic_client_commitment_change": False,
    }
