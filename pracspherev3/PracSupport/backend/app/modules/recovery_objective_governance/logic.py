from __future__ import annotations


def evaluate_recovery_objectives(
    *,
    target_rto_minutes: int,
    observed_rto_minutes: int,
    target_rpo_minutes: int,
    observed_rpo_minutes: int,
) -> dict:
    rto_met = int(
        observed_rto_minutes
    ) <= int(
        target_rto_minutes
    )

    rpo_met = int(
        observed_rpo_minutes
    ) <= int(
        target_rpo_minutes
    )

    return {
        "rto_met": rto_met,
        "rpo_met": rpo_met,
        "objectives_met": (
            rto_met
            and rpo_met
        ),
        "automatic_objective_change": False,
    }
