from __future__ import annotations


def reconstruct_incident(
    *,
    incident_key: str,
    events: list[dict],
) -> dict:
    normalized = []

    for event in events:
        timestamp = (
            event.get(
                "timestamp"
            )
            or event.get(
                "created_at"
            )
        )

        normalized.append(
            {
                "timestamp": timestamp,
                "source": event.get(
                    "source",
                    "unknown",
                ),
                "event_type": event.get(
                    "event_type",
                    "event",
                ),
                "summary": event.get(
                    "summary"
                )
                or event.get(
                    "message"
                ),
                "correlation_id": event.get(
                    "correlation_id"
                ),
            }
        )

    normalized.sort(
        key=lambda row: str(
            row.get(
                "timestamp",
                "",
            )
        )
    )

    first = (
        normalized[
            0
        ].get(
            "timestamp"
        )
        if normalized
        else None
    )

    last = (
        normalized[
            -1
        ].get(
            "timestamp"
        )
        if normalized
        else None
    )

    return {
        "incident_key": incident_key,
        "event_count": len(
            normalized
        ),
        "first_event_at": first,
        "last_event_at": last,
        "timeline": normalized,
        "reconstruction_only": True,
        "production_state_mutated": False,
    }
