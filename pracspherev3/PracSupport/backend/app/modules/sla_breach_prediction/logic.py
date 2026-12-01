from __future__ import annotations


def predict_sla_breach(
    *,
    elapsed_minutes: float,
    sla_minutes: float,
    remaining_work_units: float,
    throughput_per_minute: float,
) -> dict:
    elapsed = max(
        0.0,
        float(
            elapsed_minutes
        ),
    )

    target = max(
        1.0,
        float(
            sla_minutes
        ),
    )

    remaining = max(
        0.0,
        float(
            remaining_work_units
        ),
    )

    throughput = max(
        0.001,
        float(
            throughput_per_minute
        ),
    )

    projected_remaining = remaining / throughput
    projected_total = elapsed + projected_remaining

    risk = (
        projected_total
        /
        target
    )

    return {
        "projected_total_minutes": round(
            projected_total,
            2,
        ),
        "risk_ratio": round(
            risk,
            3,
        ),
        "classification": (
            "HIGH"
            if risk >= 1.0
            else (
                "MEDIUM"
                if risk >= 0.8
                else "LOW"
            )
        ),
        "automatic_escalation": False,
        "human_review_required": risk >= 0.8,
    }
