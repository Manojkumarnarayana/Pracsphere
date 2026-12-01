from __future__ import annotations


def detect_policy_conflicts(
    *,
    policies: list[dict],
) -> dict:
    conflicts = []

    by_field: dict[str, list[tuple[str, object]]] = {}

    for policy in policies:
        policy_key = str(
            policy.get(
                "key",
                "unknown",
            )
        )

        rules = dict(
            policy.get(
                "rules",
                {}
            )
        )

        for field, value in rules.items():
            by_field.setdefault(
                str(
                    field
                ),
                [],
            ).append(
                (
                    policy_key,
                    value,
                )
            )

    for field, values in by_field.items():
        unique_values = {
            repr(
                value
            )
            for _, value in values
        }

        if len(
            unique_values
        ) > 1:
            conflicts.append(
                {
                    "field": field,
                    "policies": [
                        key
                        for key, _ in values
                    ],
                }
            )

    return {
        "conflicts": conflicts,
        "conflict_count": len(
            conflicts
        ),
        "automatic_conflict_resolution": False,
        "human_resolution_required": bool(
            conflicts
        ),
    }
