from __future__ import annotations


def evaluate_recovery_exercise(
    *,
    scenario_approved: bool,
    participants_confirmed: bool,
    rollback_ready: bool,
    production_mutation_allowed: bool,
) -> dict:
    ready = (
        bool(
            scenario_approved
        )
        and bool(
            participants_confirmed
        )
        and bool(
            rollback_ready
        )
    )

    return {
        "ready": ready,
        "simulation_only": not bool(
            production_mutation_allowed
        ),
        "automatic_exercise_start": False,
        "human_start_required": True,
    }
