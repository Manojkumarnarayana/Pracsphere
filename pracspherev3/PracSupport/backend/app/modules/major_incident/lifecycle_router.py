"""Batch D major incident management API.

Replaces the thin batch-14 router at the same base paths. Publishing
customer-facing content requires ``major_incidents.public_update``,
which is deliberately stronger than the internal-update permission.
"""

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.modules.customers.agent_workspace.router import require_permission_of
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.major_incident import lifecycle
from app.modules.major_incident.lifecycle_schema import (
    ActionCreate,
    ActionPatch,
    AffectedServiceInput,
    AffectedUsersUpdate,
    ChangeCreateFromMi,
    CommandRolesAssign,
    DuplicateOf,
    IncidentsLink,
    InternalUpdateCreate,
    MajorIncidentDeclare,
    MajorIncidentPatch,
    OrganizationsAdd,
    PirCreate,
    PirPatch,
    PirStep,
    PrefillRequest,
    ProblemCreateFromMi,
    PublicUpdateCreate,
    ReasonRequest,
    RecordLink,
    ResolveRequest,
    SeverityChange,
    SituationUpdate,
    StakeholderUpdateCreate,
    StatusChange,
)

router = APIRouter(tags=["Major Incident Management"])


READ = require_any_permission("major_incidents.read")
WRITE = require_any_permission("major_incidents.write")
DECLARE = require_any_permission("major_incidents.declare")
COMMAND = require_any_permission("major_incidents.command")
STAKEHOLDER = require_any_permission("major_incidents.stakeholder_update")
PUBLIC = require_any_permission("major_incidents.public_update")
PIR_READ = require_any_permission("pir.read", "major_incidents.read")
PIR_WRITE = require_any_permission("pir.write")
PIR_APPROVE = require_any_permission("pir.approve")


# ------------------------------------------------------------------
# List / dashboard  (static paths before /{number})
# ------------------------------------------------------------------

@router.get("/major-incidents")
async def list_major_incidents(
    search: str | None = Query(default=None, max_length=100),
    state: list[str] | None = Query(default=None),
    severity: str | None = None,
    service: str | None = None,
    commander: str | None = None,
    team: str | None = None,
    active_only: bool = False,
    has_public_update: bool | None = None,
    pir_status: str | None = None,
    started_from: datetime | None = None,
    started_to: datetime | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _user: AuthUser = Depends(READ),
):
    items, total = await lifecycle.list_major_incidents_full(
        search=search,
        states=state,
        severity=severity,
        service=service,
        commander=commander,
        team=team,
        active_only=active_only,
        has_public_update=has_public_update,
        pir_status=pir_status,
        started_from=started_from,
        started_to=started_to,
        page=page,
        page_size=page_size,
    )

    return {"items": items, "total": total}


@router.get("/major-incidents/dashboard")
async def major_incident_dashboard(
    _user: AuthUser = Depends(READ),
):
    return await lifecycle.dashboard()


@router.get("/major-incidents/service-options")
async def service_options(
    _user: AuthUser = Depends(READ),
):
    items = await lifecycle.service_options()

    return {"items": items, "total": len(items)}


@router.post("/major-incidents/prefill")
async def prefill(
    payload: PrefillRequest,
    _user: AuthUser = Depends(DECLARE),
):
    return await lifecycle.prefill_from_incidents(
        payload.incident_numbers
    )


@router.post("/major-incidents", status_code=201)
async def declare_major_incident(
    payload: MajorIncidentDeclare,
    user: AuthUser = Depends(DECLARE),
):
    return await lifecycle.declare_major_incident(
        payload, actor=user
    )


# ------------------------------------------------------------------
# Detail / activity
# ------------------------------------------------------------------

@router.get("/major-incidents/{number}")
async def major_incident_detail(
    number: str,
    _user: AuthUser = Depends(READ),
):
    return await lifecycle.major_incident_detail(number)


@router.get("/major-incidents/{number}/activity")
async def major_incident_activity(
    number: str,
    _user: AuthUser = Depends(READ),
):
    items = await lifecycle.major_incident_activity(number)

    return {"items": items, "total": len(items)}


@router.patch("/major-incidents/{number}")
async def patch_major_incident(
    number: str,
    payload: MajorIncidentPatch,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.patch_major_incident(
        number, payload, actor=user
    )


# ------------------------------------------------------------------
# Lifecycle
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/status")
async def change_status(
    number: str,
    payload: StatusChange,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.change_status(
        number, payload, actor=user
    )


@router.get("/major-incidents/{number}/lifecycle")
async def major_incident_lifecycle(
    number: str,
    _user: AuthUser = Depends(READ),
):
    return await lifecycle.mi_lifecycle(number)


@router.post("/major-incidents/{number}/severity")
async def change_severity(
    number: str,
    payload: SeverityChange,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.change_severity(
        number, payload, actor=user
    )


@router.post("/major-incidents/{number}/resolve")
async def resolve_major_incident(
    number: str,
    payload: ResolveRequest,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.resolve_major_incident(
        number, payload, actor=user
    )


@router.post("/major-incidents/{number}/reopen")
async def reopen_major_incident(
    number: str,
    payload: ReasonRequest,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.reopen_major_incident(
        number, payload.reason, actor=user
    )


@router.post("/major-incidents/{number}/cancel")
async def cancel_major_incident(
    number: str,
    payload: ReasonRequest,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.cancel_major_incident(
        number, payload.reason, actor=user
    )


@router.post("/major-incidents/{number}/close")
async def close_major_incident(
    number: str,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.close_major_incident(
        number, actor=user
    )


@router.post("/major-incidents/{number}/duplicate-of")
async def mark_duplicate(
    number: str,
    payload: DuplicateOf,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.mark_duplicate(
        number, payload.duplicate_of_number, actor=user
    )


# ------------------------------------------------------------------
# Command roles / situation
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/command-roles")
async def assign_command_roles(
    number: str,
    payload: CommandRolesAssign,
    user: AuthUser = Depends(COMMAND),
):
    return await lifecycle.assign_command_roles(
        number, payload, actor=user
    )


@router.post("/major-incidents/{number}/situation")
async def update_situation(
    number: str,
    payload: SituationUpdate,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.update_situation(
        number, payload, actor=user
    )


# ------------------------------------------------------------------
# Communications
# ------------------------------------------------------------------

@router.post(
    "/major-incidents/{number}/updates/internal", status_code=201
)
async def post_internal_update(
    number: str,
    payload: InternalUpdateCreate,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.post_internal_update(
        number, payload, actor=user
    )


@router.post(
    "/major-incidents/{number}/updates/stakeholder", status_code=201
)
async def post_stakeholder_update(
    number: str,
    payload: StakeholderUpdateCreate,
    user: AuthUser = Depends(STAKEHOLDER),
):
    return await lifecycle.post_stakeholder_update(
        number, payload, actor=user
    )


@router.post(
    "/major-incidents/{number}/updates/public", status_code=201
)
async def publish_public_update(
    number: str,
    payload: PublicUpdateCreate,
    user: AuthUser = Depends(PUBLIC),
):
    return await lifecycle.publish_public_update(
        number, payload, actor=user
    )


@router.get("/major-incidents/{number}/updates")
async def list_updates(
    number: str,
    visibility: str | None = Query(
        default=None, pattern="^(internal|stakeholder|public)$"
    ),
    _user: AuthUser = Depends(READ),
):
    items = await lifecycle.list_updates(
        number, visibility=visibility
    )

    return {"items": items, "total": len(items)}


# ------------------------------------------------------------------
# Affected services / organisations / users
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/services")
async def upsert_affected_service(
    number: str,
    payload: AffectedServiceInput,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.upsert_affected_service(
        number, payload, actor=user
    )


@router.post("/major-incidents/{number}/services/{ci_key}/recover")
async def recover_affected_service(
    number: str,
    ci_key: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.recover_affected_service(
        number, ci_key, actor=user
    )


@router.delete("/major-incidents/{number}/services/{ci_key}")
async def remove_affected_service(
    number: str,
    ci_key: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.remove_affected_service(
        number, ci_key, actor=user
    )


@router.post("/major-incidents/{number}/organizations")
async def add_organizations(
    number: str,
    payload: OrganizationsAdd,
    user: AuthUser = Depends(WRITE),
):
    await lifecycle.add_organizations(
        number, payload.organization_ids, actor=user
    )

    return await lifecycle.major_incident_detail(number)


@router.delete(
    "/major-incidents/{number}/organizations/{organization_id}"
)
async def remove_organization(
    number: str,
    organization_id: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.remove_organization(
        number, organization_id, actor=user
    )


@router.post("/major-incidents/{number}/affected-users")
async def set_affected_users(
    number: str,
    payload: AffectedUsersUpdate,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.set_affected_users(
        number, payload, actor=user
    )


# ------------------------------------------------------------------
# Incident linking
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/incidents")
async def link_incidents(
    number: str,
    payload: IncidentsLink,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.link_incidents(
        number,
        incident_numbers=payload.incident_numbers,
        actor=user,
    )


@router.delete("/major-incidents/{number}/incidents/{incident_number}")
async def unlink_incident(
    number: str,
    incident_number: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.unlink_incident(
        number, incident_number, actor=user
    )


@router.get("/major-incidents/{number}/incidents")
async def linked_incidents(
    number: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _user: AuthUser = Depends(READ),
):
    return await lifecycle.linked_incidents(
        number, page=page, page_size=page_size
    )


@router.get("/major-incidents/{number}/incident-suggestions")
async def incident_suggestions(
    number: str,
    _user: AuthUser = Depends(READ),
):
    items = await lifecycle.incident_suggestions(number)

    return {"items": items, "total": len(items)}


# ------------------------------------------------------------------
# Problem / change / bug linking
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/problems")
async def link_problem(
    number: str,
    payload: RecordLink,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.link_problem(
        number, payload.number, actor=user
    )


@router.post("/major-incidents/{number}/problems/create", status_code=201)
async def create_problem(
    number: str,
    payload: ProblemCreateFromMi,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.create_problem_for_mi(
        number, payload, actor=user
    )


@router.delete("/major-incidents/{number}/problems/{problem_number}")
async def unlink_problem(
    number: str,
    problem_number: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.unlink_related(
        number, kind="problem", target=problem_number, actor=user
    )


@router.post("/major-incidents/{number}/changes")
async def link_change(
    number: str,
    payload: RecordLink,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.link_change(
        number, payload.number, actor=user
    )


@router.post("/major-incidents/{number}/changes/create", status_code=201)
async def create_change(
    number: str,
    payload: ChangeCreateFromMi,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.create_change_for_mi(
        number, payload, actor=user
    )


@router.delete("/major-incidents/{number}/changes/{change_number}")
async def unlink_change(
    number: str,
    change_number: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.unlink_related(
        number, kind="change", target=change_number, actor=user
    )


@router.post("/major-incidents/{number}/bugs")
async def link_bug(
    number: str,
    payload: RecordLink,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.link_bug(
        number, payload.number, actor=user
    )


@router.delete("/major-incidents/{number}/bugs/{bug_number}")
async def unlink_bug(
    number: str,
    bug_number: str,
    user: AuthUser = Depends(WRITE),
):
    return await lifecycle.unlink_related(
        number, kind="bug", target=bug_number, actor=user
    )


# ------------------------------------------------------------------
# Post-incident review
# ------------------------------------------------------------------

@router.post("/major-incidents/{number}/review", status_code=201)
async def create_pir(
    number: str,
    payload: PirCreate,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.create_pir_full(
        number, payload, actor=user
    )


@router.get("/major-incidents/{number}/review")
async def get_pir(
    number: str,
    _user: AuthUser = Depends(PIR_READ),
):
    return await lifecycle.get_pir(number)


@router.patch("/major-incidents/{number}/review")
async def update_pir(
    number: str,
    payload: PirPatch,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.update_pir(
        number, payload, actor=user
    )


@router.post("/major-incidents/{number}/review/submit")
async def submit_pir(
    number: str,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.transition_pir(
        number, "submit", actor=user
    )


@router.post("/major-incidents/{number}/review/approve")
async def approve_pir(
    number: str,
    user: AuthUser = Depends(PIR_APPROVE),
):
    return await lifecycle.transition_pir(
        number, "approve", actor=user
    )


@router.post("/major-incidents/{number}/review/complete")
async def complete_pir(
    number: str,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.transition_pir(
        number, "complete", actor=user
    )


@router.get("/major-incidents/{number}/review/lifecycle")
async def pir_lifecycle(
    number: str,
    user: AuthUser = Depends(PIR_READ),
):
    return await lifecycle.pir_lifecycle(number, actor=user)


@router.post("/major-incidents/{number}/review/steps")
async def record_pir_step(
    number: str,
    payload: PirStep,
    user: AuthUser = Depends(PIR_WRITE),
):
    # Approving is the maker-checker step and needs pir.approve.
    if payload.step == "approved" and payload.completed:
        require_permission_of(user, "pir.approve")

    action = {
        "in_review": "submit",
        "approved": "approve",
        "completed": "complete",
    }[payload.step]

    return await lifecycle.transition_pir(
        number, action, actor=user, completed=payload.completed
    )


@router.post(
    "/major-incidents/{number}/review/actions", status_code=201
)
async def create_action(
    number: str,
    payload: ActionCreate,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.create_action(
        number, payload, actor=user
    )


@router.patch("/major-incidents/{number}/review/actions/{action_id}")
async def update_action(
    number: str,
    action_id: str,
    payload: ActionPatch,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.update_action(
        number, action_id, payload, actor=user
    )


@router.post(
    "/major-incidents/{number}/review/actions/{action_id}/complete"
)
async def complete_action(
    number: str,
    action_id: str,
    user: AuthUser = Depends(PIR_WRITE),
):
    return await lifecycle.complete_action(
        number, action_id, actor=user
    )


# ------------------------------------------------------------------
# Cross-MI review / action listings
# ------------------------------------------------------------------

@router.get("/post-incident-reviews")
async def list_pirs(
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _user: AuthUser = Depends(PIR_READ),
):
    items, total = await lifecycle.list_pirs_full(
        status=status, page=page, page_size=page_size
    )

    return {"items": items, "total": total}


@router.get("/post-incident-actions")
async def list_actions(
    status: str | None = None,
    owner_id: str | None = None,
    overdue_only: bool = False,
    _user: AuthUser = Depends(PIR_READ),
):
    items = await lifecycle.list_actions_full(
        status=status,
        owner_id=owner_id,
        overdue_only=overdue_only,
    )

    return {"items": items, "total": len(items)}
