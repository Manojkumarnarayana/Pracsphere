from __future__ import annotations


def predict_incident_risk(
    *,
    error_rate_percent: float,
    latency_regression_percent: float,
    alert_volume_delta_percent: float,
    dependency_risk_score: float,
    recent_change_count: int,
) -> dict:
    score = (
        max(
            0.0,
            float(
                error_rate_percent
            )
        )
        *
        3.0
        +
        max(
            0.0,
            float(
                latency_regression_percent
            )
        )
        *
        1.5
        +
        max(
            0.0,
            float(
                alert_volume_delta_percent
            )
        )
        *
        0.8
        +
        max(
            0.0,
            float(
                dependency_risk_score
            )
        )
        *
        0.35
        +
        max(
            0,
            int(
                recent_change_count
            )
        )
        *
        4.0
    )

    bounded = min(
        100.0,
        score,
    )

    return {
        "incident_risk_score": round(
            bounded,
            2,
        ),
        "classification": (
            "HIGH"
            if bounded >= 70
            else (
                "MEDIUM"
                if bounded >= 40
                else "LOW"
            )
        ),
        "automatic_incident_creation": False,
        "decision_support_only": True,
    }
