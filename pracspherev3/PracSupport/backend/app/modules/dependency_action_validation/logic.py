from __future__ import annotations


def validate_dependency_action(
    *,
    blast_radius_count: int,
    critical_dependency_count: int,
    degraded_dependency_count: int,
) -> dict:
    blocked = (
        int(
            critical_dependency_count
        ) > 0
        or int(
            degraded_dependency_count
        ) > 0
        or int(
            blast_radius_count
        ) >= 10
    )

    return {
        "valid": not blocked,
        "blocked": blocked,
        "dependency_review_required": blocked,
        "automatic_dependency_bypass": False,
    }
