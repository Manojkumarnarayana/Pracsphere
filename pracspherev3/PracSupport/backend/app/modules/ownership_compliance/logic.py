from __future__ import annotations


def evaluate_ownership_compliance(
    *,
    primary_owner_id: str | None,
    backup_owner_id: str | None,
    owner_acknowledged: bool,
) -> dict:
    primary_present = bool(
        str(
            primary_owner_id
            or ""
        ).strip()
    )

    backup_present = bool(
        str(
            backup_owner_id
            or ""
        ).strip()
    )

    compliant = (
        primary_present
        and backup_present
        and bool(
            owner_acknowledged
        )
    )

    return {
        "compliant": compliant,
        "primary_owner_present": primary_present,
        "backup_owner_present": backup_present,
        "owner_acknowledged": bool(
            owner_acknowledged
        ),
        "automatic_owner_assignment": False,
    }
