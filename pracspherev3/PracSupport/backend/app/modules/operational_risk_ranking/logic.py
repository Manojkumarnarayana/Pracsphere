from __future__ import annotations


def rank_operational_risks(
    *,
    risks: list[dict],
) -> dict:
    ranked = []

    for item in risks:
        probability = max(
            0.0,
            min(
                1.0,
                float(
                    item.get(
                        "probability",
                        0.0,
                    )
                ),
            ),
        )

        impact = max(
            0.0,
            min(
                100.0,
                float(
                    item.get(
                        "impact_score",
                        0.0,
                    )
                ),
            ),
        )

        urgency = max(
            0.0,
            min(
                100.0,
                float(
                    item.get(
                        "urgency_score",
                        0.0,
                    )
                ),
            ),
        )

        score = (
            probability
            *
            impact
            *
            0.70
            +
            urgency
            *
            0.30
        )

        ranked.append(
            {
                "key": item.get(
                    "key"
                ),
                "category": item.get(
                    "category"
                ),
                "risk_score": round(
                    score,
                    2,
                ),
            }
        )

    ranked.sort(
        key=lambda row: -row[
            "risk_score"
        ]
    )

    return {
        "ranked_risks": ranked,
        "automatic_action_execution": False,
        "decision_support_only": True,
    }
