from __future__ import annotations


def evaluate_degradation_precursors(
    *,
    saturation_percent: float,
    queue_growth_percent: float,
    error_growth_percent: float,
    latency_growth_percent: float,
) -> dict:
    precursor_score = (
        max(
            0.0,
            float(
                saturation_percent
            )
            -
            70.0
        )
        *
        0.8
        +
        max(
            0.0,
            float(
                queue_growth_percent
            )
        )
        *
        0.8
        +
        max(
            0.0,
            float(
                error_growth_percent
            )
        )
        *
        1.5
        +
        max(
            0.0,
            float(
                latency_growth_percent
            )
        )
        *
        1.0
    )

    score = min(
        100.0,
        precursor_score,
    )

    return {
        "precursor_score": round(
            score,
            2,
        ),
        "degradation_risk": score >= 40,
        "automatic_service_action": False,
    }
