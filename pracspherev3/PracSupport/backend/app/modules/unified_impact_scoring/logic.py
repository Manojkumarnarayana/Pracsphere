from __future__ import annotations


def unified_impact_score(
    *,
    service_criticality: float,
    customer_impact_percent: float,
    affected_customer_count: int,
    sla_exposure_count: int,
    executive_account_count: int,
) -> dict:
    criticality = max(
        0.0,
        min(
            100.0,
            float(
                service_criticality
            ),
        ),
    )

    customer_impact = max(
        0.0,
        min(
            100.0,
            float(
                customer_impact_percent
            ),
        ),
    )

    customer_count_score = min(
        20.0,
        max(
            0,
            int(
                affected_customer_count
            )
        )
        *
        0.5,
    )

    sla_score = min(
        15.0,
        max(
            0,
            int(
                sla_exposure_count
            )
        )
        *
        3.0,
    )

    executive_score = min(
        15.0,
        max(
            0,
            int(
                executive_account_count
            )
        )
        *
        5.0,
    )

    score = (
        criticality
        *
        0.30
        +
        customer_impact
        *
        0.20
        +
        customer_count_score
        +
        sla_score
        +
        executive_score
    )

    return {
        "unified_impact_score": round(
            min(
                100.0,
                score,
            ),
            2,
        ),
        "automatic_priority_override": False,
        "human_priority_review_required": score >= 50,
    }
