from __future__ import annotations


def govern_recommendation_queue(
    *,
    recommendations: list[dict],
) -> dict:
    ready = []
    blocked = []

    for item in recommendations:
        approved = str(
            item.get(
                "approval_state",
                ""
            )
        ).lower() == "approved"

        explanation_present = bool(
            str(
                item.get(
                    "explanation",
                    ""
                )
            ).strip()
        )

        evidence_present = bool(
            item.get(
                "evidence_count",
                0
            )
        )

        eligible = (
            approved
            and explanation_present
            and evidence_present
        )

        target = (
            ready
            if eligible
            else blocked
        )

        target.append(
            {
                "key": item.get(
                    "key"
                ),
                "eligible": eligible,
            }
        )

    return {
        "ready": ready,
        "blocked": blocked,
        "automatic_execution": False,
        "human_queue_control_required": True,
    }
