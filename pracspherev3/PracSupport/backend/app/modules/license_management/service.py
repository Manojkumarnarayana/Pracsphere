import re
from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.license_management.schema import LicenseEntitlementCreate
from sqlalchemy.exc import IntegrityError
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, insert_unique
from app.db.tables.compliance import software_inventory
from app.db.tables.license_management import license_entitlements


def _normalize(
    value: str,
):
    return re.sub(
        r"[^a-z0-9]+",
        "",
        value.lower(),
    )


async def create_entitlement(
    payload: LicenseEntitlementCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "software_name_normalized":
            _normalize(payload.software_name),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await insert_unique(pg, license_entitlements, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="License entitlement key already exists",
        ) from exc

    return serialize(
        await q.get(pg, license_entitlements, *conds(license_entitlements, {"_id": result["_id"]}))
    ) or {}


async def list_entitlements():
    pg = await current_pg()
    documents = await q.find(pg, license_entitlements, *conds(license_entitlements, {"active": True}), order_by=order(license_entitlements, [("software_name", 1)]), limit=10000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def compliance_summary():
    pg = await current_pg()
    entitlements = await q.find(pg, license_entitlements, *conds(license_entitlements, {"active": True}), order_by=order(license_entitlements, [("software_name", 1)]), limit=10000)

    software = await q.find(pg, software_inventory, limit=100000)

    results = []

    for entitlement in entitlements:
        normalized = entitlement.get(
            "software_name_normalized"
        ) or _normalize(
            entitlement["software_name"]
        )

        installs = [
            item
            for item in software
            if _normalize(
                str(item.get("name", ""))
            ) == normalized
        ]

        installed_quantity = len(
            {
                item.get("ci_key")
                for item in installs
                if item.get("ci_key")
            }
        )

        entitled_quantity = int(
            entitlement.get(
                "entitled_quantity",
                0,
            )
        )

        variance = (
            entitled_quantity
            -
            installed_quantity
        )

        if installed_quantity > entitled_quantity:
            state = "over_licensed"
        elif installed_quantity == entitled_quantity:
            state = "fully_utilized"
        else:
            state = "under_utilized"

        annualized_exposure = None

        if entitlement.get(
            "cost_per_unit"
        ) is not None:
            annualized_exposure = (
                abs(variance)
                *
                float(
                    entitlement["cost_per_unit"]
                )
            )

        results.append(
            {
                "entitlement":
                    serialize(entitlement) or {},
                "installed_quantity":
                    installed_quantity,
                "variance":
                    variance,
                "state":
                    state,
                "estimated_cost_variance":
                    annualized_exposure,
            }
        )

    return results

