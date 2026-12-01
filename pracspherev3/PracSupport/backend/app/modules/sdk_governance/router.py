
from fastapi import (
    APIRouter,
    Depends,
    Request,
)

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.sdk_governance.schema import (
    CompatibilityCheckRequest,
    CompatibilityPolicyUpsert,
)
from app.modules.sdk_governance.service import (
    create_snapshot,
    run_check,
    upsert_policy,
)


router = APIRouter(
    prefix="/sdk-governance",
    tags=["SDK Governance"],
)


@router.post("/snapshots", status_code=201)
async def snapshot(
    request: Request,
    user: AuthUser = Depends(
        require_any_permission(
            "sdk.release"
        )
    ),
):
    return await create_snapshot(
        openapi=
            request.app.openapi(),
        actor_id=
            user.id,
        label=
            "manual",
    )


@router.put("/policies/{key}")
async def policy(
    key: str,
    payload: CompatibilityPolicyUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "sdk.release"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_policy(
        payload,
        user.id,
    )


@router.post("/compatibility-check")
async def compatibility_check(
    payload: CompatibilityCheckRequest,
    request: Request,
    user: AuthUser = Depends(
        require_any_permission(
            "sdk.release"
        )
    ),
):
    return await run_check(
        baseline_snapshot_id=
            payload.baseline_snapshot_id,
        proposed_version=
            payload.proposed_version,
        policy_key=
            payload.policy_key,
        openapi=
            request.app.openapi(),
        actor_id=
            user.id,
    )