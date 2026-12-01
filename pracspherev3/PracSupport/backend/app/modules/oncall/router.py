from datetime import datetime
from app.modules.operations.settings_crud import install_settings_crud

from fastapi import APIRouter, Depends, Query

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.oncall.schema import (
    CurrentOnCallResponse,
    EscalationPolicyCreate,
    EscalationPolicyListResponse,
    EscalationPolicyResponse,
    OnCallRotationCreate,
    OnCallRotationListResponse,
    OnCallRotationResponse,
    OnCallScheduleCreate,
    OnCallScheduleListResponse,
    OnCallScheduleResponse,
)
from app.modules.oncall.service import (
    create_escalation_policy,
    create_rotation,
    create_schedule,
    current_oncall,
    list_escalation_policies,
    list_rotations,
    list_schedules,
)


router = APIRouter(
    prefix="/operations/on-call",
    tags=["On-Call"],
)

install_settings_crud(router, "/schedules", "oncall_schedules", OnCallScheduleCreate, "oncall.write")
install_settings_crud(router, "/rotations", "oncall_rotations", OnCallRotationCreate, "oncall.write")
install_settings_crud(router, "/escalation-policies", "escalation_policies", EscalationPolicyCreate, "oncall.write")


@router.get(
    "/schedules",
    response_model=OnCallScheduleListResponse,
)
async def schedules(
    _user: AuthUser = Depends(
        require_any_permission(
            "oncall.read"
        )
    ),
):
    items, total = await list_schedules()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/schedules",
    response_model=OnCallScheduleResponse,
    status_code=201,
)
async def create_schedule_endpoint(
    payload: OnCallScheduleCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "oncall.write"
        )
    ),
):
    return await create_schedule(
        payload,
        actor_id=
            user.id,
    )


@router.get(
    "/rotations",
    response_model=OnCallRotationListResponse,
)
async def rotations(
    schedule_key: str | None = Query(
        default=None
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "oncall.read"
        )
    ),
):
    items, total = await list_rotations(
        schedule_key=
            schedule_key,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/rotations",
    response_model=OnCallRotationResponse,
    status_code=201,
)
async def create_rotation_endpoint(
    payload: OnCallRotationCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "oncall.write"
        )
    ),
):
    return await create_rotation(
        payload,
        actor_id=
            user.id,
    )


@router.get(
    "/current/{schedule_key}",
    response_model=CurrentOnCallResponse,
)
async def current(
    schedule_key: str,
    at: datetime | None = Query(
        default=None
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "oncall.read"
        )
    ),
):
    return await current_oncall(
        schedule_key=
            schedule_key,
        at=
            at,
    )


@router.get(
    "/escalation-policies",
    response_model=EscalationPolicyListResponse,
)
async def escalation_policies(
    _user: AuthUser = Depends(
        require_any_permission(
            "oncall.read"
        )
    ),
):
    items, total = await list_escalation_policies()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/escalation-policies",
    response_model=EscalationPolicyResponse,
    status_code=201,
)
async def create_escalation_policy_endpoint(
    payload: EscalationPolicyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "oncall.write"
        )
    ),
):
    return await create_escalation_policy(
        payload,
        actor_id=
            user.id,
    )
