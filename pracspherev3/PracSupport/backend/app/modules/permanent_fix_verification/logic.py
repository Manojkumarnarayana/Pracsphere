from __future__ import annotations

def verify_permanent_fix(
    *,
    validation_passed: bool,
    recurrence_observation_passed: bool,
    customer_impact_resolved: bool,
    known_error_retirement_ready: bool,
    owner_signoff_present: bool,
) -> dict:
    verified = all([
        validation_passed,
        recurrence_observation_passed,
        customer_impact_resolved,
        known_error_retirement_ready,
        owner_signoff_present,
    ])
    return {
        "verified": verified,
        "automatic_problem_closure": False,
        "automatic_known_error_retirement": False,
    }
