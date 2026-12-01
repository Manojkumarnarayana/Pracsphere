from __future__ import annotations


def deployment_gate(
    *,
    regression_passed: bool,
    dry_run_passed: bool,
    approval_state: str,
    target_environment: str,
) -> dict:
    environment = str(
        target_environment
    ).lower()

    production = environment in {
        "prod",
        "production",
    }

    eligible = (
        regression_passed
        and dry_run_passed
        and approval_state == "approved"
    )

    return {
        "eligible": eligible,
        "target_environment": environment,
        "production_target": production,
        "automatic_deployment": False,
        "manual_execution_required": eligible,
        "rollback_requires_approval": production,
    }


def rollback_recommendation(
    *,
    error_rate_before: float,
    error_rate_after: float,
) -> dict:
    before = max(
        0.0,
        float(
            error_rate_before
        ),
    )

    after = max(
        0.0,
        float(
            error_rate_after
        ),
    )

    regression = after > max(
        before + 2.0,
        before * 1.5,
    )

    return {
        "rollback_recommended": regression,
        "automatic_rollback": False,
    }
