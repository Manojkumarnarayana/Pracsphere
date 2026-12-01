from __future__ import annotations


def score_provider(
    *,
    availability_percent: float,
    error_rate_percent: float,
    latency_ms: float,
    region_count: int,
    recent_failovers: int,
) -> dict:
    availability = max(
        0.0,
        min(
            100.0,
            float(
                availability_percent
            ),
        ),
    )

    error_rate = max(
        0.0,
        float(
            error_rate_percent
        ),
    )

    latency_penalty = min(
        max(
            0.0,
            float(
                latency_ms
            )
        )
        /
        100.0,
        15.0,
    )

    diversity_bonus = min(
        max(
            0,
            int(
                region_count
            )
        )
        *
        2.0,
        10.0,
    )

    failover_penalty = min(
        max(
            0,
            int(
                recent_failovers
            )
        )
        *
        3.0,
        15.0,
    )

    score = max(
        0.0,
        min(
            100.0,
            availability
            -
            error_rate
            -
            latency_penalty
            +
            diversity_bonus
            -
            failover_penalty,
        ),
    )

    return {
        "resilience_score": round(
            score,
            2,
        ),
        "classification": (
            "STRONG"
            if score >= 85
            else (
                "WATCH"
                if score >= 65
                else "WEAK"
            )
        ),
        "automatic_failover": False,
    }
