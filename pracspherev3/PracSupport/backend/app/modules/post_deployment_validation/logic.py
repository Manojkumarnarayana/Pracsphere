from __future__ import annotations


def validate_post_deployment(
    *,
    smoke_passed: bool,
    health_checks_passed: bool,
    error_rate_percent: float,
    latency_regression_percent: float,
    incident_count: int,
) -> dict:
    healthy = (
        smoke_passed
        and health_checks_passed
        and float(
            error_rate_percent
        ) <= 5.0
        and float(
            latency_regression_percent
        ) <= 20.0
        and int(
            incident_count
        ) == 0
    )

    return {
        "healthy": healthy,
        "automatic_rollback": False,
        "human_review_required": not healthy,
    }
