from __future__ import annotations


def evaluate_deployment_wave(
    *,
    wave_number: int,
    prior_wave_passed: bool,
    approval_state: str,
    error_rate_percent: float,
    customer_impact_score: float,
) -> dict:
    approved = str(
        approval_state
    ).lower() == "approved"

    healthy = (
        float(
            error_rate_percent
        ) <= 5.0
        and float(
            customer_impact_score
        ) < 70.0
    )

    eligible = (
        max(
            1,
            int(
                wave_number
            )
        ) == 1
        or prior_wave_passed
    )

    eligible = (
        eligible
        and approved
        and healthy
    )

    return {
        "eligible": eligible,
        "automatic_wave_progression": False,
        "automatic_abort": (
            float(
                error_rate_percent
            ) > 5.0
        ),
        "human_progression_approval_required": True,
    }
