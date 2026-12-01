from __future__ import annotations


def enforce_service_ownership(
    *,
    service_key: str,
    owner_id: str | None,
    backup_owner_id: str | None,
    action_requires_owner: bool,
) -> dict:
    owner_present = bool(
        str(
            owner_id
            or ""
        ).strip()
    )

    backup_present = bool(
        str(
            backup_owner_id
            or ""
        ).strip()
    )

    allowed = (
        not action_requires_owner
        or owner_present
    )

    return {
        "service_key": service_key,
        "owner_present": owner_present,
        "backup_owner_present": backup_present,
        "allowed": allowed,
        "automatic_owner_assignment": False,
    }
