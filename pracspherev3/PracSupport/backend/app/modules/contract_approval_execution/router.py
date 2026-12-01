
from fastapi import APIRouter, Depends

from app.modules.contract_approval_execution.schema import ApprovalDecision
from app.modules.contract_approval_execution.service import (
    decide_stage,
    initialize_request,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/contract-approval-execution",
    tags=["Contract Approval Execution"],
)


@router.post("/requests/{approval_request_id}/initialize")
async def initialize(
    approval_request_id: str,
    user: AuthUser = Depends(
        require_any_permission("contract.manage")
    ),
):
    return await initialize_request(
        approval_request_id,
        user.id,
    )


@router.post("/stages/{stage_id}/decision")
async def decision(
    stage_id: str,
    payload: ApprovalDecision,
    user: AuthUser = Depends(
        require_any_permission("contract.manage")
    ),
):
    raw_roles = (
        getattr(user, "roles", None)
        or getattr(user, "role_keys", None)
        or []
    )

    actor_roles = []

    for role in raw_roles:
        if isinstance(role, str):
            actor_roles.append(role)
        elif isinstance(role, dict):
            key = role.get("key")

            if key:
                actor_roles.append(str(key))
        else:
            key = getattr(role, "key", None)

            if key:
                actor_roles.append(str(key))

    return await decide_stage(
        stage_id,
        payload,
        user.id,
        actor_roles,
    )