
from fastapi import APIRouter, Depends, HTTPException

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.tenant_branding.schema import BrandingUpsert
from app.modules.tenant_branding.service import (
    get_branding,
    upsert_branding,
)
from app.modules.tenancy.scope import (
    tenant_scope,
)


router = APIRouter(
    prefix="/branding",
    tags=["Tenant Branding"],
)


@router.get("")
async def branding(
    _user: AuthUser = Depends(
        require_any_permission(
            "branding.read"
        )
    ),
):
    return await get_branding()


@router.put("")
async def update_branding(
    payload: BrandingUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "branding.manage"
        )
    ),
):
    return await upsert_branding(
        payload,
        user.id,
    )


public_router = APIRouter(
    prefix="/portal-public",
    tags=["Public Portal Branding"],
)


@public_router.get("/{tenant_key}/branding")
async def public_branding(
    tenant_key: str,
):
    from app.modules.tenancy.service import get_active_tenant

    tenant = await get_active_tenant(
        tenant_key
    )

    if tenant is None:
        raise HTTPException(
            status_code=404,
            detail="Tenant not found",
        )

    with tenant_scope(
        str(
            tenant[
                "_id"
            ]
        ),
        tenant[
            "key"
        ],
        user_id=
            "public-branding",
        workspace_role=
            "public",
    ):
        return await get_branding()