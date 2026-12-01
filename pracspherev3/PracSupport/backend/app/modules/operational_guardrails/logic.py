from __future__ import annotations


def evaluate_guardrails(
    *,
    risk_classification: str,
    approval_state: str,
    dry_run_passed: bool,
    rollback_ready: bool,
    emergency_override: bool,
) -> dict:
    risk = str(
        risk_classification
    ).upper()

    approved = str(
        approval_state
    ).lower() == "approved"

    eligible = (
        approved
        and dry_run_passed
        and rollback_ready
    )

    if risk == "HIGH":
        eligible = (
            eligible
            and emergency_override
        )

    return {
        "eligible": eligible,
        "risk_classification": risk,
        "automatic_override": False,
        "automatic_execution": False,
        "human_approval_required": True,
    }
