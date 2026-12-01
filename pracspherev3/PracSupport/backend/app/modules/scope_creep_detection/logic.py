from __future__ import annotations


def evaluate(
    *,
    work_items: list[dict],
) -> dict:
    suspicious = []
    approved_effort = 0.0
    unapproved_effort = 0.0

    for item in work_items:
        effort = max(
            0.0,
            float(
                item.get(
                    "effort_hours",
                    0.0,
                )
            ),
        )

        approved_scope = bool(
            item.get(
                "approved_scope",
                False,
            )
        )

        requirement_key = item.get(
            "requirement_key"
        )

        change_request_key = item.get(
            "change_request_key"
        )

        governed = (
            approved_scope
            or bool(requirement_key)
            or bool(change_request_key)
        )

        if governed:
            approved_effort += effort
        else:
            unapproved_effort += effort

        if not governed:
            suspicious.append(
                {
                    "work_key": item.get(
                        "work_key"
                    ),
                    "effort_hours": round(effort, 2),
                    "client_requested": bool(
                        item.get(
                            "client_requested",
                            False,
                        )
                    ),
                    "reason": "No approved requirement or change request",
                }
            )

    total_effort = (
        approved_effort
        + unapproved_effort
    )

    creep_percent = (
        unapproved_effort
        / total_effort
        * 100.0
        if total_effort > 0
        else 0.0
    )

    score = min(
        100.0,
        creep_percent * 1.4
        + len(suspicious) * 8,
    )

    return {
        "work_item_count": len(work_items),
        "suspicious_work_item_count": len(suspicious),
        "approved_effort_hours": round(approved_effort, 2),
        "unapproved_effort_hours": round(unapproved_effort, 2),
        "scope_creep_effort_percent": round(creep_percent, 2),
        "scope_creep_risk_score": round(score, 2),
        "classification": (
            "HIGH"
            if score >= 70
            else (
                "MEDIUM"
                if score >= 40
                else "LOW"
            )
        ),
        "suspicious_work_items": suspicious,
        "detection_is_advisory": True,
        "automatic_scope_change": False,
        "automatic_work_rejection": False,
    }
