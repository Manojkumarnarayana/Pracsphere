
from fastapi import APIRouter, Depends

from app.modules.customer_outcomes.schema import (
    CustomerMilestoneCreate,
    CustomerObjectiveCreate,
    EbrPresentationPackRequest,
    OutcomeScoreRequest,
)
from app.modules.customer_outcomes.service import (
    build_ebr_pack,
    create_milestone,
    create_objective,
    health_explainability,
    score_customer,
    summary,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/customer-outcomes",
    tags=["Customer Outcomes"],
)


@router.post("/objectives", status_code=201)
async def objective(
    payload: CustomerObjectiveCreate,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await create_objective(payload, user.id)


@router.post("/milestones", status_code=201)
async def milestone(
    payload: CustomerMilestoneCreate,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await create_milestone(payload, user.id)


@router.post("/score")
async def score(
    payload: OutcomeScoreRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await score_customer(payload, user.id)


@router.post("/health-explainability/{customer_key}")
async def explain(
    customer_key: str,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await health_explainability(customer_key, user.id)


@router.post("/ebr-packs")
async def ebr_pack(
    payload: EbrPresentationPackRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await build_ebr_pack(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await summary()
