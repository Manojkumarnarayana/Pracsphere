
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.support_handoffs.schema import (
    SupportHandoffClaim,
    SupportHandoffCreate,
)
from app.modules.support_handoffs.service import (
    claim_handoff,
    complete_handoff,
    queue_handoff,
    queue_summary,
)


router = APIRouter(
    prefix="/support-handoffs",
    tags=["Support Handoffs"],
)


@router.post("", status_code=201)
async def create(
    payload: SupportHandoffCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await queue_handoff(payload, user.id)


@router.post("/{handoff_id}/claim")
async def claim(
    handoff_id: str,
    payload: SupportHandoffClaim,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await claim_handoff(handoff_id, payload, user.id)


@router.post("/{handoff_id}/complete")
async def complete(
    handoff_id: str,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await complete_handoff(handoff_id, user.id)


@router.get("")
async def queue(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await queue_summary()
