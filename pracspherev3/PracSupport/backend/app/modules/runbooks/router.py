
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.runbooks.schema import (
    RemediationDecision,
    RemediationExecutionCreate,
    RemediationExecutionListResponse,
    RemediationExecutionResponse,
    RemediationPolicyCreate,
    RemediationPolicyListResponse,
    RemediationPolicyResponse,
    RunbookCreate,
    RunbookListResponse,
    RunbookResponse,
)
from app.modules.runbooks.service import (
    create_execution,
    create_remediation_policy,
    create_runbook,
    decide_execution,
    list_executions,
    list_remediation_policies,
    list_runbooks,
)


router = APIRouter(
    prefix="/automation",
    tags=["Runbooks & Remediation"],
)


@router.get(
    "/runbooks",
    response_model=RunbookListResponse,
)
async def runbooks(
    _user: AuthUser = Depends(
        require_any_permission(
            "runbooks.read"
        )
    ),
):
    items, total = await list_runbooks()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/runbooks",
    response_model=RunbookResponse,
    status_code=201,
)
async def create_runbook_endpoint(
    payload: RunbookCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "runbooks.write"
        )
    ),
):
    return await create_runbook(
        payload,
        actor_id=
            user.id,
    )


@router.get(
    "/remediation/policies",
    response_model=RemediationPolicyListResponse,
)
async def remediation_policies(
    _user: AuthUser = Depends(
        require_any_permission(
            "runbooks.read"
        )
    ),
):
    items, total = await list_remediation_policies()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/remediation/policies",
    response_model=RemediationPolicyResponse,
    status_code=201,
)
async def create_remediation_policy_endpoint(
    payload: RemediationPolicyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "runbooks.write"
        )
    ),
):
    return await create_remediation_policy(
        payload,
        actor_id=
            user.id,
    )


@router.get(
    "/remediation/executions",
    response_model=RemediationExecutionListResponse,
)
async def executions(
    _user: AuthUser = Depends(
        require_any_permission(
            "runbooks.read"
        )
    ),
):
    items, total = await list_executions()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/remediation/executions",
    response_model=RemediationExecutionResponse,
    status_code=201,
)
async def create_execution_endpoint(
    payload: RemediationExecutionCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "runbooks.execute"
        )
    ),
):
    return await create_execution(
        payload,
        actor_id=
            user.id,
    )


@router.post(
    "/remediation/executions/{number}/decision",
    response_model=RemediationExecutionResponse,
)
async def decision(
    number: str,
    payload: RemediationDecision,
    user: AuthUser = Depends(
        require_any_permission(
            "runbooks.approve"
        )
    ),
):
    return await decide_execution(
        number=
            number,
        payload=
            payload,
        actor_id=
            user.id,
    )