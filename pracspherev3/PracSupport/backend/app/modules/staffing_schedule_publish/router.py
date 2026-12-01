from fastapi import APIRouter, Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.staffing_schedule_publish.schema import StaffingPublishDecision, StaffingPublishRequestCreate
from app.modules.staffing_schedule_publish.service import decide, request_publish, summary

router = APIRouter(prefix="/staffing-schedule-publish", tags=["Staffing Schedule Publish"])


@router.post("/requests")
async def create_request(payload: StaffingPublishRequestCreate, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await request_publish(payload, user.id)


@router.post("/decisions")
async def decision(payload: StaffingPublishDecision, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await decide(payload, user.id)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await summary()
