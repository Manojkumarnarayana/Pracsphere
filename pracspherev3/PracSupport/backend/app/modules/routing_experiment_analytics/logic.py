from __future__ import annotations


def analyze_variant_metrics(
    *,
    control: dict,
    treatment: dict,
    success_metric: str,
    lower_is_better: bool = True,
) -> dict:
    control_value = float(
        control.get(
            success_metric,
            0.0,
        )
    )

    treatment_value = float(
        treatment.get(
            success_metric,
            0.0,
        )
    )

    delta = (
        control_value
        -
        treatment_value
        if lower_is_better
        else treatment_value
        -
        control_value
    )

    denominator = max(
        abs(
            control_value
        ),
        0.0001,
    )

    improvement = (
        delta
        /
        denominator
    ) * 100.0

    control_samples = int(
        control.get(
            "samples",
            0,
        )
    )

    treatment_samples = int(
        treatment.get(
            "samples",
            0,
        )
    )

    sufficient_samples = (
        control_samples >= 100
        and treatment_samples >= 100
    )

    return {
        "success_metric": success_metric,
        "improvement_percent": round(
            improvement,
            2,
        ),
        "treatment_better": delta > 0,
        "sufficient_samples": sufficient_samples,
        "promotion_recommended": (
            sufficient_samples
            and improvement >= 5.0
        ),
        "automatic_policy_promotion": False,
    }
