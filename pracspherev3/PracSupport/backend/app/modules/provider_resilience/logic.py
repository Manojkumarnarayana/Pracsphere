from __future__ import annotations


def region_score(
    region: dict,
) -> float:
    availability = float(
        region.get(
            "availability_percent",
            0.0,
        )
    )

    error_rate = float(
        region.get(
            "error_rate_percent",
            100.0,
        )
    )

    latency = float(
        region.get(
            "latency_ms",
            100000.0,
        )
    )

    return (
        availability
        -
        error_rate
        -
        min(
            latency
            /
            1000.0,
            20.0,
        )
    )


def recommend_region(
    regions: list[dict],
) -> dict:
    candidates = [
        region
        for region in regions
        if region.get(
            "state"
        ) in {
            "HEALTHY",
            "RECOVERED",
        }
    ]

    candidates.sort(
        key=region_score,
        reverse=True,
    )

    selected = (
        candidates[
            0
        ]
        if candidates
        else None
    )

    return {
        "recommended_region": (
            selected.get(
                "region_key"
            )
            if selected
            else None
        ),
        "automatic_failover_executed": False,
        "approval_required": selected is not None,
    }
