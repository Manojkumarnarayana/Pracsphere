from __future__ import annotations


def evaluate_stage_transition(
    *,
    current_stage: str,
    target_stage: str,
    exit_criteria_met: bool,
    approval_state: str,
    blockers_open: int,
) -> dict:
    approved = str(approval_state).lower() == "approved"

    allowed = (
        bool(current_stage.strip())
        and bool(target_stage.strip())
        and current_stage != target_stage
        and exit_criteria_met
        and approved
        and int(blockers_open) == 0
    )

    return {
        "allowed": allowed,
        "automatic_stage_transition": False,
        "human_transition_approval_required": True,
    }
