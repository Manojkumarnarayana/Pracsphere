from __future__ import annotations


def evaluate(
    *,
    architecture_area_defined: bool,
    measurable_target_count: int = 0,
    dependency_count: int = 0,
    security_reviewed: bool = False,
    operability_reviewed: bool = False,
    owner_present: bool,
) -> dict:
    checks = {
        "architecture_area": architecture_area_defined,
        "measurable_targets": measurable_target_count > 0,
        "dependencies_reviewable": dependency_count >= 0,
        "security_review": security_reviewed,
        "operability_review": operability_reviewed,
        "owner": owner_present,
    }

    score = (
        sum(
            1
            for value in checks.values()
            if value
        )
        / len(checks)
        * 100.0
    )

    return {
        "checks": checks,
        "technical_readiness_score": round(score, 2),
        "ready_for_review": score == 100,
        "automatic_technical_approval": False,
    }
