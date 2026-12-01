
from fastapi import APIRouter, Depends

from app.modules.governed_resolution_plans.schema import (
    ResolutionFeedbackCreate,
    ResolutionPlanCreate,
    ResolutionPlanDecision,
    ResolutionPlanStepCreate,
)
from app.modules.governed_resolution_plans.service import (
    add_step,
    create_plan,
    decide,
    feedback,
    queue,
    submit_for_approval,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/governed-resolution-plans",
    tags=["Governed Resolution Plans"],
)


@router.post("", status_code=201)
async def create(
    payload: ResolutionPlanCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await create_plan(payload, user.id)


@router.post("/{plan_id}/steps", status_code=201)
async def step(
    plan_id: str,
    payload: ResolutionPlanStepCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await add_step(plan_id, payload, user.id)


@router.post("/{plan_id}/submit")
async def submit(
    plan_id: str,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await submit_for_approval(plan_id, user.id)


@router.post("/approvals/{approval_id}/decision")
async def decision(
    approval_id: str,
    payload: ResolutionPlanDecision,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await decide(approval_id, payload, user.id)


@router.post("/{plan_id}/feedback", status_code=201)
async def create_feedback(
    plan_id: str,
    payload: ResolutionFeedbackCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await feedback(plan_id, payload, user.id)


@router.get("")
async def list_queue(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await queue()
