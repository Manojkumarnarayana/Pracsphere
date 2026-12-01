from __future__ import annotations


def evaluate_production_readiness(
    *,
    ownership_ready: bool,
    observability_ready: bool,
    support_ready: bool,
    oncall_ready: bool,
    dependency_ready: bool,
    resilience_ready: bool,
) -> dict:
    checks = {
        "ownership_ready": ownership_ready,
        "observability_ready": observability_ready,
        "support_ready": support_ready,
        "oncall_ready": oncall_ready,
        "dependency_ready": dependency_ready,
        "resilience_ready": resilience_ready,
    }

    failed = [
        key
        for key, value in checks.items()
        if not value
    ]

    return {
        "ready": len(
            failed
        ) == 0,
        "failed_checks": failed,
        "automatic_production_approval": False,
    }
