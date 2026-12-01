from __future__ import annotations


def recommend_postmortem_actions(
    *,
    contributing_factors: list[str],
    repeated_failure_count: int,
    ownership_gap_count: int,
    monitoring_gap_count: int,
) -> dict:
    recommendations = []

    if int(
        repeated_failure_count
    ) > 0:
        recommendations.append(
            "CREATE_PROBLEM_RECORD"
        )

    if int(
        ownership_gap_count
    ) > 0:
        recommendations.append(
            "ASSIGN_CORRECTIVE_ACTION_OWNER"
        )

    if int(
        monitoring_gap_count
    ) > 0:
        recommendations.append(
            "IMPROVE_MONITORING_COVERAGE"
        )

    if any(
        "capacity" in str(
            factor
        ).lower()
        for factor in contributing_factors
    ):
        recommendations.append(
            "REVIEW_CAPACITY_PLAN"
        )

    return {
        "recommendations": recommendations,
        "automatic_corrective_action_execution": False,
        "human_approval_required": bool(
            recommendations
        ),
    }
