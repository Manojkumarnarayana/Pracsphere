from __future__ import annotations


def simulate_command_scenario(
    *,
    baseline_impact_score: float,
    mitigation_effect_percent: float,
    staffing_gain_percent: float,
    provider_recovery_percent: float,
) -> dict:
    baseline = max(
        0.0,
        min(
            100.0,
            float(
                baseline_impact_score
            ),
        ),
    )

    mitigation = max(
        0.0,
        min(
            100.0,
            float(
                mitigation_effect_percent
            ),
        ),
    )

    staffing = max(
        0.0,
        min(
            100.0,
            float(
                staffing_gain_percent
            ),
        ),
    )

    provider = max(
        0.0,
        min(
            100.0,
            float(
                provider_recovery_percent
            ),
        ),
    )

    reduction = min(
        90.0,
        mitigation
        *
        0.50
        +
        staffing
        *
        0.20
        +
        provider
        *
        0.30,
    )

    projected = max(
        0.0,
        baseline
        *
        (
            1.0
            -
            reduction
            /
            100.0
        ),
    )

    return {
        "baseline_impact_score": round(
            baseline,
            2,
        ),
        "projected_impact_score": round(
            projected,
            2,
        ),
        "projected_reduction_percent": round(
            reduction,
            2,
        ),
        "simulation_only": True,
        "production_state_mutated": False,
    }
