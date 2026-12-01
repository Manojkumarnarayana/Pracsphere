from __future__ import annotations


def score_failover_readiness(
    *,
    alternate_capacity_percent: float,
    dependency_readiness_percent: float,
    data_replication_percent: float,
    runbook_readiness_percent: float,
) -> dict:
    score = (
        max(
            0.0,
            min(
                100.0,
                float(
                    alternate_capacity_percent
                ),
            ),
        )
        *
        0.30
        +
        max(
            0.0,
            min(
                100.0,
                float(
                    dependency_readiness_percent
                ),
            ),
        )
        *
        0.25
        +
        max(
            0.0,
            min(
                100.0,
                float(
                    data_replication_percent
                ),
            ),
        )
        *
        0.30
        +
        max(
            0.0,
            min(
                100.0,
                float(
                    runbook_readiness_percent
                ),
            ),
        )
        *
        0.15
    )

    return {
        "failover_readiness_score": round(
            score,
            2,
        ),
        "ready": score >= 85.0,
        "automatic_failover": False,
    }
