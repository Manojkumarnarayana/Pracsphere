from __future__ import annotations


def evaluate(
    *,
    planned_cadence_days: int,
    days_since_last_meeting: int = 0,
    attendee_count: int = 0,
    required_attendee_count: int = 0,
    mom_published: bool = False,
    open_action_count: int = 0,
) -> dict:
    cadence = max(
        1,
        int(planned_cadence_days),
    )

    since = max(
        0,
        int(days_since_last_meeting),
    )

    attendees = max(
        0,
        int(attendee_count),
    )

    required = max(
        0,
        int(required_attendee_count),
    )

    cadence_overdue = max(
        0,
        since - cadence,
    )

    quorum_met = (
        attendees >= required
        if required > 0
        else True
    )

    governance_score = 100.0

    governance_score -= min(
        40.0,
        cadence_overdue * 4,
    )

    if not quorum_met:
        governance_score -= 25.0

    if not mom_published:
        governance_score -= 15.0

    governance_score -= min(
        20.0,
        max(0, int(open_action_count)) * 2,
    )

    governance_score = max(
        0.0,
        governance_score,
    )

    return {
        "planned_cadence_days": cadence,
        "days_since_last_meeting": since,
        "cadence_overdue_days": cadence_overdue,
        "quorum_met": quorum_met,
        "mom_published": mom_published,
        "open_action_count": max(
            0,
            int(open_action_count),
        ),
        "governance_health_score": round(
            governance_score,
            2,
        ),
        "automatic_meeting_creation": False,
        "automatic_mom_publication": False,
    }
