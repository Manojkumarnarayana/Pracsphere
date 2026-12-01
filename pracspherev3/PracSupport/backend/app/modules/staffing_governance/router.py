
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.staffing_governance.schema import (
    StaffingScheduleDecision,
    StaffingScheduleProposalCreate,
)
from app.modules.staffing_governance.service import (
    create_proposal,
    decide,
    summary,
)


router = APIRouter(
    prefix="/staffing-governance",
    tags=["Staffing Governance"],
)


@router.post("/proposals", status_code=201)
async def proposal(
    payload: StaffingScheduleProposalCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await create_proposal(payload, user.id)


@router.post("/decisions")
async def decision(
    payload: StaffingScheduleDecision,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await decide(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
