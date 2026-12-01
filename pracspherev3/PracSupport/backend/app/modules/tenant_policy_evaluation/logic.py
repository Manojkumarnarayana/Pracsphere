from __future__ import annotations


def evaluate_tenant_policy(
    *,
    active_tenant_id: str,
    resource_tenant_id: str,
    requested_action: str,
    allowed_actions: list[str],
) -> dict:
    tenant_match = (
        str(
            active_tenant_id
        )
        ==
        str(
            resource_tenant_id
        )
    )

    action_allowed = (
        str(
            requested_action
        )
        in {
            str(
                item
            )
            for item in allowed_actions
        }
    )

    allowed = (
        tenant_match
        and action_allowed
    )

    return {
        "allowed": allowed,
        "tenant_match": tenant_match,
        "action_allowed": action_allowed,
        "caller_supplied_tenant_trusted": False,
        "active_tenant_context_required": True,
    }
