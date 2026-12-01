
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.incident_comms_workflow.schema import (
    IncidentCommDecision,
    IncidentCommDraftFromTemplate,
    IncidentCommTemplateUpsert,
)
from app.modules.incident_comms_workflow.service import (
    decide,
    draft_from_template,
    publish,
    summary,
    upsert_template,
)


router = APIRouter(
    prefix="/incident-comms-workflow",
    tags=["Incident Communication Workflow"],
)


@router.post("/templates")
async def template(
    payload: IncidentCommTemplateUpsert,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await upsert_template(payload, user.id)


@router.post("/drafts", status_code=201)
async def draft(
    payload: IncidentCommDraftFromTemplate,
    user: AuthUser = Depends(require_any_permission("incident.manage")),
):
    return await draft_from_template(payload, user.id)


@router.post("/approvals/{approval_id}/decision")
async def approval_decision(
    approval_id: str,
    payload: IncidentCommDecision,
    user: AuthUser = Depends(require_any_permission("incident.manage")),
):
    return await decide(approval_id, payload, user.id)


@router.post("/messages/{message_id}/publish")
async def publish_message(
    message_id: str,
    user: AuthUser = Depends(require_any_permission("incident.manage")),
):
    return await publish(message_id, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
