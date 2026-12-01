
from fastapi import APIRouter, Depends

from app.modules.customer_success_actions.schema import (
    CustomerSuccessActionItemCreate,
    CustomerSuccessActionPlanCreate,
)
from app.modules.customer_success_actions.service import (
    active_plans,
    add_action,
    create_plan,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/customer-success-actions",
    tags=["Customer Success Actions"],
)


@router.post("/plans", status_code=201)
async def plan(
    payload: CustomerSuccessActionPlanCreate,
    user: AuthUser = Depends(
        require_any_permission("customer_success.manage")
    ),
):
    return await create_plan(
        payload,
        user.id,
    )


@router.post("/plans/{plan_id}/items", status_code=201)
async def action(
    plan_id: str,
    payload: CustomerSuccessActionItemCreate,
    user: AuthUser = Depends(
        require_any_permission("customer_success.manage")
    ),
):
    return await add_action(
        plan_id,
        payload,
        user.id,
    )


@router.get("/plans")
async def plans(
    _user: AuthUser = Depends(
        require_any_permission(
            "operations.read", "support.read", "customers.read"
        )
    ),
):
    return await active_plans()