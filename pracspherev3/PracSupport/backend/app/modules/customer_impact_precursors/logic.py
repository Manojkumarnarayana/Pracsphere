from __future__ import annotations


def evaluate_customer_impact_precursors(
    *,
    support_contact_growth_percent: float,
    sla_risk_count: int,
    executive_account_risk_count: int,
    affected_customer_count: int,
) -> dict:
    score = min(
        100.0,
        max(
            0.0,
            float(
                support_contact_growth_percent
            )
        )
        *
        0.8
        +
        max(
            0,
            int(
                sla_risk_count
            )
        )
        *
        5.0
        +
        max(
            0,
            int(
                executive_account_risk_count
            )
        )
        *
        8.0
        +
        min(
            30.0,
            max(
                0,
                int(
                    affected_customer_count
                )
            )
            *
            1.5,
        ),
    )

    return {
        "customer_impact_precursor_score": round(
            score,
            2,
        ),
        "material_precursor": score >= 40,
        "automatic_customer_contact": False,
    }
