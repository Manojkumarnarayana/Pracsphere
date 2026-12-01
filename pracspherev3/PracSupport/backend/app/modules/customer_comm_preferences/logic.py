from __future__ import annotations


def resolve_channels(
    *,
    requested_channels: list[str],
    allowed_channels: list[str],
    quiet_hours_active: bool,
    severity: str,
) -> dict:
    requested = [
        str(
            channel
        ).lower()
        for channel in requested_channels
    ]

    allowed = {
        str(
            channel
        ).lower()
        for channel in allowed_channels
    }

    selected = [
        channel
        for channel in requested
        if channel in allowed
    ]

    critical = str(
        severity
    ).upper() in {
        "CRITICAL",
        "SEV1",
        "P1",
    }

    if quiet_hours_active and not critical:
        selected = []

    return {
        "channels": selected,
        "quiet_hours_suppressed": quiet_hours_active and not critical,
        "critical_override": quiet_hours_active and critical,
    }
