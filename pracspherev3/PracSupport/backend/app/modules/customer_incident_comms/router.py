
from fastapi import APIRouter, Depends

from app.modules.customer_incident_comms.schema import CustomerIncidentMessageCreate
from app.modules.customer_incident_comms.service import (
    create_message,
    publish_message,
    recent_messages,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/customer-incident-comms",
    tags=["Customer Incident Communications"],
)


@router.post("/messages", status_code=201)
async def create(
    payload: CustomerIncidentMessageCreate,
    user: AuthUser = Depends(
        require_any_permission("incident.manage")
    ),
):
    return await create_message(
        payload,
        user.id,
    )


@router.post("/messages/{message_id}/publish")
async def publish(
    message_id: str,
    user: AuthUser = Depends(
        require_any_permission("incident.manage")
    ),
):
    return await publish_message(
        message_id,
        user.id,
    )


@router.get("/messages")
async def messages(
    _user: AuthUser = Depends(
        require_any_permission("incident.read")
    ),
):
    return await recent_messages()