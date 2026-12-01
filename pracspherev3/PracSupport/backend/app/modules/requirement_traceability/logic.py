from __future__ import annotations


def evaluate(
    *,
    requirements: list[dict],
) -> dict:
    rows = []

    for requirement in requirements:
        approved = bool(
            requirement.get(
                "approved",
                False,
            )
        )

        deliverables = list(
            requirement.get(
                "deliverable_keys",
                [],
            )
        )

        tests = list(
            requirement.get(
                "test_keys",
                [],
            )
        )

        change_requests = list(
            requirement.get(
                "change_request_keys",
                [],
            )
        )

        traced = bool(
            deliverables
            and tests
        )

        rows.append(
            {
                "requirement_key": requirement.get(
                    "requirement_key"
                ),
                "approved": approved,
                "deliverable_count": len(deliverables),
                "test_count": len(tests),
                "change_request_count": len(change_requests),
                "fully_traced": traced,
            }
        )

    approved_rows = [
        row
        for row in rows
        if row["approved"]
    ]

    fully_traced = [
        row
        for row in approved_rows
        if row["fully_traced"]
    ]

    coverage = (
        len(fully_traced)
        / len(approved_rows)
        * 100.0
        if approved_rows
        else 100.0
    )

    return {
        "requirement_count": len(rows),
        "approved_requirement_count": len(approved_rows),
        "fully_traced_approved_count": len(fully_traced),
        "traceability_coverage_percent": round(coverage, 2),
        "untraced_approved_requirements": [
            row["requirement_key"]
            for row in approved_rows
            if not row["fully_traced"]
        ],
        "automatic_traceability_change": False,
    }
