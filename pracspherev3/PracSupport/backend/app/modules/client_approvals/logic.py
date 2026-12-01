from __future__ import annotations


def evaluate(
    *,
    age_days: int = 0,
    days_until_due: int,
    approval_state: str = "pending",
    customer_impact: bool = True,
    escalation_threshold_days: int = 3,
) -> dict:
    age = max(
        0,
        int(age_days),
    )

    threshold = max(
        0,
        int(escalation_threshold_days),
    )

    state = str(
        approval_state
    ).lower()

    pending = state in {
        "pending",
        "requested",
        "changes_requested",
    }

    overdue_days = max(
        0,
        -int(days_until_due),
    )

    escalation_needed = (
        pending
        and (
            overdue_days >= threshold
            or (
                customer_impact
                and overdue_days > 0
            )
        )
    )

    risk = min(
        100.0,
        age * 2
        + overdue_days * 8
        + (15 if customer_impact and pending else 0),
    )

    return {
        "age_days": age,
        "days_until_due": int(days_until_due),
        "approval_state": approval_state,
        "pending": pending,
        "overdue_days": overdue_days,
        "approval_risk_score": round(risk, 2),
        "escalation_recommended": escalation_needed,
        "automatic_approval": False,
        "automatic_escalation": False,
    }
