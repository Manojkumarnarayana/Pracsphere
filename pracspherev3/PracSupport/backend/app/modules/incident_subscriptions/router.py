
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.incident_subscriptions.schema import MajorIncidentSubscriptionUpsert
from app.modules.incident_subscriptions.service import (
    subscriptions,
    upsert_subscription,
)


router = APIRouter(
    prefix="/incident-subscriptions",
    tags=["Incident Subscriptions"],
)


@router.post("")
async def upsert(
    payload: MajorIncidentSubscriptionUpsert,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await upsert_subscription(payload, user.id)


@router.get("")
async def list_all(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await subscriptions()
