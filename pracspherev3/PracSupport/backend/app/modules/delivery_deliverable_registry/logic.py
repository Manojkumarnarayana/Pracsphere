from __future__ import annotations


def evaluate_deliverable(
    *,
    owner_present: bool,
    acceptance_criteria_present: bool,
    quality_review_complete: bool,
    client_signoff_required: bool,
    client_signoff_complete: bool,
) -> dict:
    signoff_ok = (
        not client_signoff_required
        or client_signoff_complete
    )

    ready_for_acceptance = all(
        [
            owner_present,
            acceptance_criteria_present,
            quality_review_complete,
            signoff_ok,
        ]
    )

    return {
        "ready_for_acceptance": ready_for_acceptance,
        "automatic_deliverable_acceptance": False,
        "automatic_client_signoff": False,
    }
