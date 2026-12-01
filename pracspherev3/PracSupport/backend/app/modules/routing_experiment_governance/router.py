
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.routing_experiment_governance.schema import (
    PromotionDecision,
    SignificanceRequest,
)
from app.modules.routing_experiment_governance.service import (
    decide_promotion,
    evaluate_significance,
    summary,
)


router = APIRouter(
    prefix="/routing-experiment-governance",
    tags=["Routing Experiment Governance"],
)


@router.post("/significance")
async def significance(
    payload: SignificanceRequest,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await evaluate_significance(payload, user.id)


@router.post("/promotions")
async def promotion(
    payload: PromotionDecision,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await decide_promotion(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
