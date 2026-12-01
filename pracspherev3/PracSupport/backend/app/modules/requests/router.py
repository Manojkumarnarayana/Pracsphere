
from fastapi import (
    APIRouter,
    Depends,
    Query,
)

from app.modules.identity.dependencies import (
    require_any_permission,
)
from app.modules.identity.schema import AuthUser
from app.modules.requests.schema import (
    FulfilmentTaskListResponse,
    FulfilmentTaskResponse,
    FulfilmentTaskUpdate,
    RequestCreate,
    RequestDetail,
    RequestListResponse,
    RequestStateUpdate,
)
from app.modules.requests.service import (
    create_service_request,
    get_service_request,
    list_fulfilment_tasks,
    list_service_requests,
    update_fulfilment_task,
    update_request_state,
)


router = APIRouter(
    prefix="/requests",
    tags=["Service Requests"],
)


@router.get(
    "",
    response_model=RequestListResponse,
)
async def list_requests_endpoint(
    requested_for_user_id: str | None = Query(
        default=None
    ),
    customer_organization_id: str | None = Query(
        default=None
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "requests.read"
        )
    ),
):
    items, total = await list_service_requests(
        requested_for_user_id=
            requested_for_user_id,
        customer_organization_id=
            customer_organization_id,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "",
    response_model=RequestDetail,
    status_code=201,
)
async def create_request_endpoint(
    payload: RequestCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "requests.create"
        )
    ),
):
    return await create_service_request(
        payload,
        actor_id=user.id,
    )


# NOTE: declared before "/{identifier}" so "tasks" is not treated as a request id.
@router.get(
    "/tasks",
    response_model=FulfilmentTaskListResponse,
)
async def list_tasks_endpoint(
    state: str | None = Query(
        default=None
    ),
    assignment_group: str | None = Query(
        default=None
    ),
    assigned_to: str | None = Query(
        default=None
    ),
    request_number: str | None = Query(
        default=None
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "requests.read",
            "requests.fulfil",
        )
    ),
):
    items, total = await list_fulfilment_tasks(
        state=state,
        assignment_group=assignment_group,
        assigned_to=assigned_to,
        request_number=request_number,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.get(
    "/{identifier}",
    response_model=RequestDetail,
)
async def get_request_endpoint(
    identifier: str,
    _user: AuthUser = Depends(
        require_any_permission(
            "requests.read"
        )
    ),
):
    return await get_service_request(
        identifier,
    )




@router.patch(
    "/{identifier}/state",
    response_model=RequestDetail,
)
async def update_request_state_endpoint(
    identifier: str,
    payload: RequestStateUpdate,
    user: AuthUser = Depends(
        require_any_permission(
            "requests.fulfil"
        )
    ),
):
    return await update_request_state(
        identifier,
        state=
            payload.state,
        actor_id=
            user.id,
    )


@router.patch(
    "/tasks/{identifier}",
    response_model=FulfilmentTaskResponse,
)
async def update_task_endpoint(
    identifier: str,
    payload: FulfilmentTaskUpdate,
    user: AuthUser = Depends(
        require_any_permission(
            "requests.fulfil"
        )
    ),
):
    return await update_fulfilment_task(
        identifier,
        payload.model_dump(
            exclude_unset=True
        ),
        actor_id=user.id,
    )