from __future__ import annotations

from datetime import datetime, timezone


def evaluate_resilience_exception(
    *,
    approval_state: str,
    expires_at: datetime,
    compensating_control_present: bool,
) -> dict:
    approved = str(
        approval_state
    ).lower() == "approved"

    active = (
        approved
        and expires_at > datetime.now(
            timezone.utc
        )
        and bool(
            compensating_control_present
        )
    )

    return {
        "active": active,
        "automatic_exception": False,
        "automatic_extension": False,
    }
