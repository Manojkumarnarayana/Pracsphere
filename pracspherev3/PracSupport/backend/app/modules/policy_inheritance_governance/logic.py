from __future__ import annotations


def resolve_policy_inheritance(
    *,
    parent_policy: dict,
    child_policy: dict,
    protected_fields: list[str],
) -> dict:
    resolved = dict(
        parent_policy
    )

    protected = {
        str(
            item
        )
        for item in protected_fields
    }

    blocked_overrides = []

    for key, value in child_policy.items():
        if key in protected and key in parent_policy:
            blocked_overrides.append(
                key
            )
            continue

        resolved[
            key
        ] = value

    return {
        "resolved_policy": resolved,
        "blocked_overrides": sorted(
            blocked_overrides
        ),
        "automatic_parent_override": False,
        "governed_inheritance": True,
    }
