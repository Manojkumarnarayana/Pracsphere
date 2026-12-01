
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.recurring_obligations.schema import (
    ObligationCompleteRequest,
    RecurringObligationRuleUpsert,
)
from app.modules.recurring_obligations.service import (
    complete_instance,
    export_audit,
    upsert_rule,
)


router = APIRouter(
    prefix="/recurring-obligations",
    tags=["Recurring Obligations"],
)


@router.put("/rules/{key}")
async def rule(
    key: str,
    payload: RecurringObligationRuleUpsert,
    user: AuthUser = Depends(
        require_any_permission("contract.manage")
    ),
):
    payload.key = key.upper()

    return await upsert_rule(
        payload,
        user.id,
    )


@router.post("/instances/{instance_id}/complete")
async def complete(
    instance_id: str,
    payload: ObligationCompleteRequest,
    user: AuthUser = Depends(
        require_any_permission("contract.manage")
    ),
):
    return await complete_instance(
        instance_id,
        payload,
        user.id,
    )


@router.post("/contracts/{contract_id}/audit-export")
async def audit_export(
    contract_id: str,
    user: AuthUser = Depends(
        require_any_permission("contract.manage")
    ),
):
    return await export_audit(
        contract_id,
        user.id,
    )