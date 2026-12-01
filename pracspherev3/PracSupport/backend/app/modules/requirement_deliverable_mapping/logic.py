from __future__ import annotations


def evaluate(
    *,
    mappings: list[dict],
) -> dict:
    rows = []

    for mapping in mappings:
        approved = bool(
            mapping.get(
                "approved_requirement",
                False,
            )
        )

        deliverables = list(
            mapping.get(
                "deliverable_keys",
                [],
            )
        )

        rows.append(
            {
                "requirement_key": mapping.get(
                    "requirement_key"
                ),
                "approved_requirement": approved,
                "deliverable_count": len(deliverables),
                "mapped": bool(deliverables),
            }
        )

    approved_rows = [
        row
        for row in rows
        if row["approved_requirement"]
    ]

    covered_rows = [
        row
        for row in approved_rows
        if row["mapped"]
    ]

    coverage = (
        len(covered_rows)
        / len(approved_rows)
        * 100.0
        if approved_rows
        else 100.0
    )

    return {
        "mapping_count": len(rows),
        "approved_requirement_count": len(approved_rows),
        "mapped_approved_requirement_count": len(covered_rows),
        "coverage_percent": round(coverage, 2),
        "unmapped_approved_requirements": [
            row["requirement_key"]
            for row in approved_rows
            if not row["mapped"]
        ],
        "automatic_deliverable_mapping": False,
    }
