
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.status_page.schema import (
    PublicStatusResponse,
    StatusComponentCreate,
    StatusComponentResponse,
    StatusIncidentCreate,
    StatusIncidentResponse,
    StatusIncidentUpdateCreate,
)
from app.modules.status_page.service import (
    create_component,
    create_status_incident,
    list_components,
    public_status,
    update_status_incident,
)


router = APIRouter(
    prefix="/status",
    tags=["Status Page"],
)


@router.get(
    "/public",
    response_model=PublicStatusResponse,
)
async def public():
    return await public_status()


@router.get(
    "/components",
)
async def components(
    _user: AuthUser = Depends(
        require_any_permission(
            "status.read"
        )
    ),
):
    items = await list_components()

    return {
        "items":
            items,
        "total":
            len(
                items
            ),
    }


@router.post(
    "/components",
    response_model=StatusComponentResponse,
    status_code=201,
)
async def create_component_endpoint(
    payload: StatusComponentCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "status.write"
        )
    ),
):
    return await create_component(
        payload,
        actor_id=
            user.id,
    )


@router.post(
    "/incidents",
    response_model=StatusIncidentResponse,
    status_code=201,
)
async def create_incident(
    payload: StatusIncidentCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "status.write"
        )
    ),
):
    return await create_status_incident(
        payload,
        actor_id=
            user.id,
    )


@router.post(
    "/incidents/{number}/updates",
    response_model=StatusIncidentResponse,
)
async def update_incident(
    number: str,
    payload: StatusIncidentUpdateCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "status.write"
        )
    ),
):
    return await update_status_incident(
        number=
            number,
        payload=
            payload,
        actor_id=
            user.id,
    )