from fastapi import APIRouter, Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.success_campaign_milestones.schema import CampaignMilestoneCreate, CampaignMilestoneUpdate
from app.modules.success_campaign_milestones.service import create, summary, update

router = APIRouter(prefix="/success-campaign-milestones", tags=["Success Campaign Milestones"])


@router.post("/milestones")
async def milestone(payload: CampaignMilestoneCreate, user: AuthUser = Depends(require_any_permission("customer_success.manage"))):
    return await create(payload, user.id)


@router.post("/milestones/update")
async def update_milestone(payload: CampaignMilestoneUpdate, user: AuthUser = Depends(require_any_permission("customer_success.manage"))):
    return await update(payload, user.id)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("customer_success.manage"))):
    return await summary()
