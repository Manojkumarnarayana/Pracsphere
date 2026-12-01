
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.major_incident.schema import (
    CommunicationCreate,
    MajorIncidentCreate,
    MajorIncidentListResponse,
    MajorIncidentResponse,
    MajorIncidentUpdate,
    PIRCreate,
    PIRListResponse,
    PIRResponse,
)
from app.modules.major_incident.service import (
    add_communication,
    create_major_incident,
    create_pir,
    get_timeline,
    list_major_incidents,
    list_pirs,
    update_major_incident,
)


router = APIRouter(
    tags=["Major Incident Management"],
)


@router.get(
    "/major-incidents",
    response_model=MajorIncidentListResponse,
)
async def major_incidents(
    _user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.read"
        )
    ),
):
    items, total = await list_major_incidents()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/major-incidents",
    response_model=MajorIncidentResponse,
    status_code=201,
)
async def create_major_incident_endpoint(
    payload: MajorIncidentCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.write"
        )
    ),
):
    return await create_major_incident(
        payload,
        actor_id=
            user.id,
    )


@router.patch(
    "/major-incidents/{number}",
    response_model=MajorIncidentResponse,
)
async def update_major_incident_endpoint(
    number: str,
    payload: MajorIncidentUpdate,
    user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.write"
        )
    ),
):
    return await update_major_incident(
        number=
            number,
        payload=
            payload,
        actor_id=
            user.id,
    )


@router.post(
    "/major-incidents/{number}/communications",
    status_code=201,
)
async def communication(
    number: str,
    payload: CommunicationCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.write"
        )
    ),
):
    return await add_communication(
        number=
            number,
        payload=
            payload,
        actor_id=
            user.id,
    )


@router.get(
    "/major-incidents/{number}/timeline",
)
async def timeline(
    number: str,
    _user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.read"
        )
    ),
):
    items = await get_timeline(
        number=
            number,
    )

    return {
        "items":
            items,
        "total":
            len(
                items
            ),
    }


@router.get(
    "/post-incident-reviews",
    response_model=PIRListResponse,
)
async def pirs(
    _user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.read"
        )
    ),
):
    items, total = await list_pirs()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/post-incident-reviews",
    response_model=PIRResponse,
    status_code=201,
)
async def create_pir_endpoint(
    payload: PIRCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "major_incidents.write"
        )
    ),
):
    return await create_pir(
        payload,
        actor_id=
            user.id,
    )