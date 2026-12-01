
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.retention_analytics.schema import RetentionSnapshotRequest
from app.modules.retention_analytics.service import (
    compute_retention,
    latest,
)


router = APIRouter(
    prefix="/retention-analytics",
    tags=["Retention Analytics"],
)


@router.post("/snapshots")
async def snapshot(
    payload: RetentionSnapshotRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "revenue_expansion.manage"
        )
    ),
):
    return await compute_retention(
        payload,
        user.id,
    )


@router.get("/latest")
async def latest_snapshot(
    _user: AuthUser = Depends(
        require_any_permission(
            "revenue_expansion.read"
        )
    ),
):
    return {
        "item":
            await latest()
    }