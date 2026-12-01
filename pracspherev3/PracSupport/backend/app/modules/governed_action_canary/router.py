
from fastapi import APIRouter, Depends

from app.modules.governed_action_canary.schema import (
    CanaryRequestCreate,
    CompensationDecision,
    CompensationRequestCreate,
)
from app.modules.governed_action_canary.service import (
    create_canary,
    decide_compensation,
    request_compensation,
    summary,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/governed-action-canary",
    tags=["Governed Action Canary"],
)


@router.post("/runs")
async def canary(
    payload: CanaryRequestCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await create_canary(payload, user.id)


@router.post("/compensation-requests")
async def compensation(
    payload: CompensationRequestCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await request_compensation(payload, user.id)


@router.post("/compensation-decisions")
async def compensation_decision(
    payload: CompensationDecision,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await decide_compensation(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
