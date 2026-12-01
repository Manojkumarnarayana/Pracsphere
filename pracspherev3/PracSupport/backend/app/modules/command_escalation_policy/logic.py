from __future__ import annotations


def evaluate_escalation_policy(
    *,
    major_incident_risk: float,
    unified_impact_score: float,
    customer_escalation_count: int,
    executive_account_count: int,
) -> dict:
    score = min(
        100.0,
        max(
            0.0,
            float(
                major_incident_risk
            )
        )
        *
        0.45
        +
        max(
            0.0,
            float(
                unified_impact_score
            )
        )
        *
        0.35
        +
        min(
            10.0,
            max(
                0,
                int(
                    customer_escalation_count
                )
            )
            *
            2.0,
        )
        +
        min(
            10.0,
            max(
                0,
                int(
                    executive_account_count
                )
            )
            *
            2.5,
        ),
    )

    return {
        "escalation_score": round(
            score,
            2,
        ),
        "commander_review_required": score >= 50,
        "executive_review_required": score >= 70,
        "automatic_escalation": False,
    }
