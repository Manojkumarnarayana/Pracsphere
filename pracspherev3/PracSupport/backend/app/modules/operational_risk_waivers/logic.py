from __future__ import annotations

from datetime import datetime, timezone


def evaluate_operational_risk_waiver(
    *,
    approval_state: str,
    expires_at: datetime,
    compensating_control_present: bool,
    owner_present: bool,
) -> dict:
    approved = str(
        approval_state
    ).lower() == "approved"

    active = (
        approved
        and expires_at > datetime.now(
            timezone.utc
        )
        and compensating_control_present
        and owner_present
    )

    return {
        "active": active,
        "automatic_risk_acceptance": False,
        "automatic_waiver_extension": False,
    }
