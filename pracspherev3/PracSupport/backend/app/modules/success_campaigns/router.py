
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.success_campaigns.schema import (
    CampaignBuildRequest,
    CustomerSuccessCampaignUpsert,
    CustomerSuccessSegmentUpsert,
)
from app.modules.success_campaigns.service import (
    build_campaign,
    summary,
    upsert_campaign,
    upsert_segment,
)


router = APIRouter(
    prefix="/success-campaigns",
    tags=["Success Campaigns"],
)


@router.post("/segments")
async def segment(
    payload: CustomerSuccessSegmentUpsert,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await upsert_segment(payload, user.id)


@router.post("/campaigns")
async def campaign(
    payload: CustomerSuccessCampaignUpsert,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await upsert_campaign(payload, user.id)


@router.post("/build")
async def build(
    payload: CampaignBuildRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await build_campaign(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await summary()
