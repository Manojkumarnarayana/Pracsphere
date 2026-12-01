
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.license_management.schema import (
    LicenseEntitlementCreate,
    LicenseEntitlementResponse,
)
from app.modules.license_management.service import (
    compliance_summary,
    create_entitlement,
    list_entitlements,
)


router = APIRouter(
    prefix="/assets/licenses",
    tags=["License Compliance"],
)


@router.get("")
async def entitlements(
    _user: AuthUser = Depends(
        require_any_permission(
            "assets.read"
        )
    ),
):
    items, total = await list_entitlements()

    return {
        "items": items,
        "total": total,
    }


@router.post(
    "",
    response_model=LicenseEntitlementResponse,
    status_code=201,
)
async def create_entitlement_endpoint(
    payload: LicenseEntitlementCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "assets.write"
        )
    ),
):
    return await create_entitlement(
        payload,
        actor_id=user.id,
    )


@router.get("/compliance")
async def license_compliance(
    _user: AuthUser = Depends(
        require_any_permission(
            "assets.read"
        )
    ),
):
    items = await compliance_summary()

    return {
        "items": items,
        "total": len(items),
    }