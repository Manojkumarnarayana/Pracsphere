from __future__ import annotations


def score_dr_readiness(
    *,
    recovery_plan_percent: float,
    test_recency_percent: float,
    backup_assurance_percent: float,
    ownership_percent: float,
) -> dict:
    values = [
        max(
            0.0,
            min(
                100.0,
                float(
                    recovery_plan_percent
                ),
            ),
        ),
        max(
            0.0,
            min(
                100.0,
                float(
                    test_recency_percent
                ),
            ),
        ),
        max(
            0.0,
            min(
                100.0,
                float(
                    backup_assurance_percent
                ),
            ),
        ),
        max(
            0.0,
            min(
                100.0,
                float(
                    ownership_percent
                ),
            ),
        ),
    ]

    score = (
        values[
            0
        ]
        *
        0.30
        +
        values[
            1
        ]
        *
        0.25
        +
        values[
            2
        ]
        *
        0.30
        +
        values[
            3
        ]
        *
        0.15
    )

    return {
        "readiness_score": round(
            score,
            2,
        ),
        "classification": (
            "READY"
            if score >= 85
            else (
                "PARTIAL"
                if score >= 65
                else "AT_RISK"
            )
        ),
        "automatic_failover": False,
    }
