from __future__ import annotations


def build_post_exercise_findings(
    *,
    observations: list[dict],
) -> dict:
    findings = []

    for item in observations:
        if bool(
            item.get(
                "passed",
                False,
            )
        ):
            continue

        findings.append(
            {
                "control_key": item.get(
                    "control_key"
                ),
                "severity": str(
                    item.get(
                        "severity",
                        "MEDIUM",
                    )
                ).upper(),
                "owner_id": item.get(
                    "owner_id"
                ),
            }
        )

    owner_gap_count = sum(
        1
        for item in findings
        if not str(
            item.get(
                "owner_id"
            )
            or ""
        ).strip()
    )

    return {
        "findings": findings,
        "finding_count": len(
            findings
        ),
        "owner_gap_count": owner_gap_count,
        "automatic_remediation_execution": False,
    }
