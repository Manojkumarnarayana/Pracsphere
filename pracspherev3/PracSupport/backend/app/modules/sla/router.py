from datetime import UTC, datetime, timedelta

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.sla import (
    nullable_set,
    sla_calendars,
    sla_escalation_policies,
    sla_holiday_calendars,
    sla_instances,
    sla_policies,
)
from app.modules.identity.dependencies import (
    require_any_permission,
)
from app.modules.identity.schema import AuthUser
from app.modules.sla import engine
from app.modules.sla.schema import (
    EngineRunRequest,
    EngineRunResponse,
    EscalationPolicyCreate,
    EscalationPolicyListResponse,
    EscalationPolicyResponse,
    EscalationPolicyUpdate,
    HolidayCalendarCreate,
    HolidayCalendarListResponse,
    HolidayCalendarResponse,
    HolidayCalendarUpdate,
    SlaCalendarCreate,
    SlaCalendarListResponse,
    SlaCalendarResponse,
    SlaEvaluationResponse,
    SlaOverviewResponse,
    SlaPolicyCreate,
    SlaPolicyListResponse,
    SlaPolicyResponse,
    SlaPolicyUpdate,
    SlaTransitionInput,
)
from app.modules.sla.service import (
    apply_pause_condition,
    create_calendar,
    evaluate_breaches,
    list_calendars,
    serialize,
)
from app.platform.audit.service import write_audit_event


router = APIRouter(
    prefix="/sla",
    tags=["SLA"],
)


async def _audit_config(
    *,
    action: str,
    entity_id: str,
    actor: AuthUser,
    body: str,
) -> None:
    await write_audit_event(
        entity_type="sla_configuration",
        entity_id=entity_id,
        action=action,
        actor_id=actor.id,
        metadata={"body": body, "author_name": actor.display_name},
    )


# ------------------------------------------------------------------
# Business calendars
# ------------------------------------------------------------------

@router.get(
    "/calendars",
    response_model=SlaCalendarListResponse,
)
async def list_calendars_endpoint(
    _user: AuthUser = Depends(
        require_any_permission("sla.read")
    ),
):
    items, total = await list_calendars()

    return {"items": items, "total": total}


@router.post(
    "/calendars",
    response_model=SlaCalendarResponse,
)
async def create_calendar_endpoint(
    payload: SlaCalendarCreate,
    user: AuthUser = Depends(
        require_any_permission("sla.configure")
    ),
):
    if payload.mode == "business_hours" and not payload.business_windows:
        raise HTTPException(
            status_code=400,
            detail="Business-hours calendars need at least one window",
        )

    result = await create_calendar(payload)

    await _audit_config(
        action="sla.calendar_saved",
        entity_id=payload.key,
        actor=user,
        body=f"Business calendar {payload.name} saved.",
    )

    return result


# ------------------------------------------------------------------
# SLA policies
# ------------------------------------------------------------------

@router.get("/policies", response_model=SlaPolicyListResponse)
async def list_policies(
    include_inactive: bool = True,
    _user: AuthUser = Depends(require_any_permission("sla.read")),
):
    conds = []

    if not include_inactive:
        conds.append(sla_policies.c.active.is_(True))

    documents = await q.find(
        await current_pg(),
        sla_policies,
        *conds,
        order_by=[sla_policies.c.priority.asc(), sla_policies.c.key.asc()],
        limit=500,
    )

    return {
        "items": [serialize(document) for document in documents],
        "total": len(documents),
    }


@router.post("/policies", response_model=SlaPolicyResponse, status_code=201)
async def create_policy(
    payload: SlaPolicyCreate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    if payload.response_minutes is None and payload.resolution_minutes is None:
        raise HTTPException(
            status_code=400,
            detail="A policy needs a response or resolution target",
        )

    pg = await current_pg()

    existing = await q.get(pg, sla_policies, sla_policies.c.key == payload.key)

    if existing is not None:
        raise HTTPException(status_code=409, detail="Policy key already exists")

    calendar = await q.get(
        pg,
        sla_calendars,
        sla_calendars.c.key == payload.calendar_key,
        sla_calendars.c.active.is_(True),
    )

    if calendar is None:
        raise HTTPException(status_code=400, detail="Unknown business calendar")

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "created_at": now,
        "updated_at": now,
        "created_by": user.id,
        "updated_by": user.id,
    }

    stored = await q.insert(pg, sla_policies, document)
    document["_id"] = stored["_id"]

    await _audit_config(
        action="sla.policy_created",
        entity_id=payload.key,
        actor=user,
        body=f"SLA policy {payload.name} created.",
    )

    return serialize(document)


@router.patch("/policies/{key}", response_model=SlaPolicyResponse)
async def update_policy(
    key: str,
    payload: SlaPolicyUpdate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    pg = await current_pg()

    if "calendar_key" in updates:
        calendar = await q.get(
            pg,
            sla_calendars,
            sla_calendars.c.key == updates["calendar_key"],
            sla_calendars.c.active.is_(True),
        )

        if calendar is None:
            raise HTTPException(
                status_code=400, detail="Unknown business calendar"
            )

    updates["updated_at"] = datetime.now(UTC)
    updates["updated_by"] = user.id

    updated = await q.update_one(
        pg,
        sla_policies,
        sla_policies.c.key == key,
        **nullable_set(sla_policies, updates),
    )

    if updated is None:
        raise HTTPException(status_code=404, detail="Policy not found")

    changed = ", ".join(
        field for field in updates if field not in ("updated_at", "updated_by")
    )

    await _audit_config(
        action=(
            "sla.policy_disabled"
            if updates.get("active") is False
            else "sla.policy_updated"
        ),
        entity_id=key,
        actor=user,
        body=f"SLA policy {key} updated ({changed}).",
    )

    # Existing SLA instances keep their snapshotted targets; policy
    # edits affect newly created requests only.
    return serialize(updated)


# ------------------------------------------------------------------
# Holiday calendars
# ------------------------------------------------------------------

@router.get(
    "/holiday-calendars",
    response_model=HolidayCalendarListResponse,
)
async def list_holiday_calendars(
    _user: AuthUser = Depends(require_any_permission("sla.read")),
):
    documents = await q.find(
        await current_pg(),
        sla_holiday_calendars,
        order_by=sla_holiday_calendars.c.name.asc(),
        limit=100,
    )

    return {
        "items": [serialize(document) for document in documents],
        "total": len(documents),
    }


@router.post(
    "/holiday-calendars",
    response_model=HolidayCalendarResponse,
    status_code=201,
)
async def create_holiday_calendar(
    payload: HolidayCalendarCreate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    pg = await current_pg()

    existing = await q.get(
        pg,
        sla_holiday_calendars,
        sla_holiday_calendars.c.key == payload.key,
    )

    if existing is not None:
        raise HTTPException(
            status_code=409, detail="Holiday calendar key already exists"
        )

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "created_at": now,
        "updated_at": now,
        "created_by": user.id,
    }

    stored = await q.insert(pg, sla_holiday_calendars, document)
    document["_id"] = stored["_id"]

    await _audit_config(
        action="sla.holiday_calendar_saved",
        entity_id=payload.key,
        actor=user,
        body=(
            f"Holiday calendar {payload.name} saved "
            f"({len(payload.entries)} holidays)."
        ),
    )

    return serialize(document)


@router.patch(
    "/holiday-calendars/{key}",
    response_model=HolidayCalendarResponse,
)
async def update_holiday_calendar(
    key: str,
    payload: HolidayCalendarUpdate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    if "entries" in updates:
        updates["entries"] = [
            entry if isinstance(entry, dict) else entry
            for entry in updates["entries"]
        ]

    updates["updated_at"] = datetime.now(UTC)

    updated = await q.update_one(
        await current_pg(),
        sla_holiday_calendars,
        sla_holiday_calendars.c.key == key,
        **nullable_set(sla_holiday_calendars, updates),
    )

    if updated is None:
        raise HTTPException(status_code=404, detail="Holiday calendar not found")

    await _audit_config(
        action="sla.holiday_calendar_saved",
        entity_id=key,
        actor=user,
        body=f"Holiday calendar {key} updated.",
    )

    return serialize(updated)


# ------------------------------------------------------------------
# Escalation policies
# ------------------------------------------------------------------

@router.get(
    "/escalation-policies",
    response_model=EscalationPolicyListResponse,
)
async def list_escalation_policies(
    _user: AuthUser = Depends(require_any_permission("sla.read")),
):
    documents = await q.find(
        await current_pg(),
        sla_escalation_policies,
        order_by=sla_escalation_policies.c.name.asc(),
        limit=100,
    )

    return {
        "items": [serialize(document) for document in documents],
        "total": len(documents),
    }


@router.post(
    "/escalation-policies",
    response_model=EscalationPolicyResponse,
    status_code=201,
)
async def create_escalation_policy(
    payload: EscalationPolicyCreate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    pg = await current_pg()

    existing = await q.get(
        pg,
        sla_escalation_policies,
        sla_escalation_policies.c.key == payload.key,
    )

    if existing is not None:
        raise HTTPException(
            status_code=409, detail="Escalation policy key already exists"
        )

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "created_at": now,
        "updated_at": now,
        "created_by": user.id,
    }

    stored = await q.insert(pg, sla_escalation_policies, document)
    document["_id"] = stored["_id"]

    await _audit_config(
        action="sla.escalation_policy_saved",
        entity_id=payload.key,
        actor=user,
        body=f"Escalation policy {payload.name} saved.",
    )

    return serialize(document)


@router.patch(
    "/escalation-policies/{key}",
    response_model=EscalationPolicyResponse,
)
async def update_escalation_policy(
    key: str,
    payload: EscalationPolicyUpdate,
    user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")

    updates["updated_at"] = datetime.now(UTC)

    updated = await q.update_one(
        await current_pg(),
        sla_escalation_policies,
        sla_escalation_policies.c.key == key,
        **nullable_set(sla_escalation_policies, updates),
    )

    if updated is None:
        raise HTTPException(
            status_code=404, detail="Escalation policy not found"
        )

    await _audit_config(
        action="sla.escalation_policy_saved",
        entity_id=key,
        actor=user,
        body=f"Escalation policy {key} updated.",
    )

    return serialize(updated)


# ------------------------------------------------------------------
# Engine
# ------------------------------------------------------------------

@router.post("/engine/run", response_model=EngineRunResponse)
async def run_engine_endpoint(
    payload: EngineRunRequest,
    _user: AuthUser = Depends(require_any_permission("sla.configure")),
):
    if payload.now is not None and not payload.record_number:
        raise HTTPException(
            status_code=400,
            detail=(
                "A clock override must be scoped to a record_number"
            ),
        )

    return await engine.run_engine(
        now=payload.now,
        limit=payload.limit,
        record_number=payload.record_number,
    )


@router.get("/overview", response_model=SlaOverviewResponse)
async def sla_overview(
    _user: AuthUser = Depends(require_any_permission("sla.read")),
):
    now = datetime.now(UTC)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # One aggregate query: each tile is a filtered count over the
    # Batch B instances of the current tenant.
    from sqlalchemy import and_, func, select

    from app.db.tenancy import where

    c = sla_instances.c

    def tally(*conds):
        return func.count().filter(and_(*conds))

    tiles = {
        "active_timers": tally(c.state.in_(["running", "paused"])),
        "paused": tally(c.state == "paused"),
        "at_risk": tally(c.state == "running", c.warning_state == "at_risk"),
        "breached_open": tally(c.state == "breached", c.completed_at.is_(None)),
        "first_response_met_today": tally(
            c.sla_type == "first_response", c.met_at >= day_start
        ),
        "first_response_breached_today": tally(
            c.sla_type == "first_response", c.breached_at >= day_start
        ),
        "resolution_met_today": tally(
            c.sla_type == "resolution", c.met_at >= day_start
        ),
        "resolution_breached_today": tally(
            c.sla_type == "resolution", c.breached_at >= day_start
        ),
    }

    row = (
        await (await current_pg()).execute(
            select(*[expr.label(name) for name, expr in tiles.items()])
            .select_from(sla_instances)
            .where(
                where(
                    sla_instances,
                    c.sla_type.in_(["first_response", "resolution"]),
                )
            )
        )
    ).one()

    return {name: int(row._mapping[name]) for name in tiles}


# ------------------------------------------------------------------
# Legacy endpoints (service_requests still use the Batch-07 path)
# ------------------------------------------------------------------

@router.post(
    "/transition",
    response_model=SlaEvaluationResponse,
)
async def transition_endpoint(
    payload: SlaTransitionInput,
    user: AuthUser = Depends(
        require_any_permission(
            "sla.write",
            "incidents.update",
            "requests.fulfil",
        )
    ),
):
    paused, resumed = await apply_pause_condition(
        record_number=payload.record_number,
        state=payload.state,
        actor_id=user.id,
    )

    return {
        "evaluated": paused + resumed,
        "breached": 0,
        "paused": paused,
        "resumed": resumed,
    }


@router.post(
    "/evaluate",
    response_model=SlaEvaluationResponse,
)
async def evaluate_endpoint(
    user: AuthUser = Depends(
        require_any_permission("sla.write")
    ),
):
    legacy = await evaluate_breaches(
        actor_id=user.id,
    )

    # Also advance the Batch B engine so the button keeps meaning
    # "evaluate everything now".
    await engine.run_engine()

    return legacy
