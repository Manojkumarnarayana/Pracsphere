from __future__ import annotations


def prioritize_recommendations(
    *,
    recommendations: list[dict],
) -> dict:
    rows = []

    for item in recommendations:
        risk_reduction = max(
            0.0,
            float(
                item.get(
                    "risk_reduction_score",
                    0.0,
                )
            ),
        )

        impact = max(
            0.0,
            float(
                item.get(
                    "impact_score",
                    0.0,
                )
            ),
        )

        confidence = max(
            0.0,
            min(
                1.0,
                float(
                    item.get(
                        "confidence",
                        0.0,
                    )
                ),
            ),
        )

        effort = max(
            1.0,
            float(
                item.get(
                    "effort_score",
                    1.0,
                )
            ),
        )

        priority = (
            risk_reduction
            *
            0.40
            +
            impact
            *
            0.35
        ) * confidence / effort

        rows.append(
            {
                "key": item.get(
                    "key"
                ),
                "priority_score": round(
                    priority,
                    4,
                ),
                "requires_approval": bool(
                    item.get(
                        "requires_approval",
                        True,
                    )
                ),
            }
        )

    rows.sort(
        key=lambda row: -row[
            "priority_score"
        ]
    )

    return {
        "prioritized_recommendations": rows,
        "automatic_execution": False,
        "approval_gates_preserved": True,
    }
