from __future__ import annotations


def evaluate_provider_action_gate(
    *,
    provider_risk_score: float,
    alternate_provider_ready: bool,
    customer_impact_reviewed: bool,
    approval_state: str,
) -> dict:
    approved = str(
        approval_state
    ).lower() == "approved"

    eligible = (
        approved
        and alternate_provider_ready
        and customer_impact_reviewed
    )

    return {
        "eligible": eligible,
        "provider_risk_score": max(
            0.0,
            float(
                provider_risk_score
            ),
        ),
        "automatic_provider_switch": False,
        "manual_provider_action_required": eligible,
    }
