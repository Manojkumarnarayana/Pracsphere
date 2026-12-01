
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.service_health.schema import ServiceHealthSnapshotCreate
from app.modules.service_health.service import (
    create_snapshot,
    current_health,
)


router = APIRouter(
    prefix="/service-health",
    tags=["Service Health"],
)


@router.post("/snapshots", status_code=201)
async def snapshot(
    payload: ServiceHealthSnapshotCreate,
    user: AuthUser = Depends(
        require_any_permission("incident.manage")
    ),
):
    return await create_snapshot(
        payload,
        user.id,
    )


@router.get("/current")
async def current(
    _user: AuthUser = Depends(
        require_any_permission(
            "operations.read", "support.read", "customers.read"
        )
    ),
):
    return await current_health()