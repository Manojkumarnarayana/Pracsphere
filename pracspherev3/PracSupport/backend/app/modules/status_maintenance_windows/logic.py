from __future__ import annotations

from datetime import datetime, timezone


def window_state(
    *,
    starts_at: datetime,
    ends_at: datetime,
    now: datetime | None = None,
) -> str:
    current = now or datetime.now(
        timezone.utc
    )

    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(
            tzinfo=timezone.utc
        )

    if ends_at.tzinfo is None:
        ends_at = ends_at.replace(
            tzinfo=timezone.utc
        )

    if current < starts_at:
        return "SCHEDULED"

    if current <= ends_at:
        return "ACTIVE"

    return "COMPLETED"


def public_maintenance_payload(
    record: dict,
) -> dict:
    allowed = {
        "key",
        "name",
        "summary",
        "starts_at",
        "ends_at",
        "affected_services",
        "state",
    }

    return {
        key: value
        for key, value in record.items()
        if key in allowed
    }
