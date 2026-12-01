
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.turn_provisioning.schema import (
    TurnProfileUpsert,
    TurnRotateRequest,
)
from app.modules.turn_provisioning.service import (
    render_profile,
    rotate_secret,
    upsert_profile,
)


router = APIRouter(
    prefix="/turn-provisioning",
    tags=["TURN Provisioning"],
)


@router.put("/profiles/{key}")
async def profile(
    key: str,
    payload: TurnProfileUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "voice_gateway.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_profile(
        payload,
        user.id,
    )


@router.post("/profiles/{key}/render")
async def render(
    key: str,
    user: AuthUser = Depends(
        require_any_permission(
            "voice_gateway.manage"
        )
    ),
):
    return await render_profile(
        key,
        user.id,
    )


@router.post("/rotate")
async def rotate(
    payload: TurnRotateRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "voice_gateway.manage"
        )
    ),
):
    return await rotate_secret(
        payload,
        user.id,
    )