"""Batch C problem-management lifecycle.

Builds the full ITIL problem workflow on top of the thin Batch-14
problem module: validated status transitions, ownership, structured
RCA and workarounds, known-error marking, safe known-issue
publication, and incident/bug/change linking with activity on both
sides.

Extends the existing ``problems`` and ``known_errors`` collections -
legacy documents remain valid (legacy state "investigating" is treated
as under_investigation).
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, cast, literal, or_
from sqlalchemy.dialects.postgresql import JSONB

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.delivery import delivery_items, item_links
from app.db.tables.problem_mi import known_errors as KE
from app.db.tables.problem_mi import known_issue_followers as KF
from app.db.tables.problem_mi import problems as P

from app.modules.customers.agent_workspace.service import (
    to_agent_activity,
)
from app.modules.customers.employee_portal.router import (
    resolve_actor_names,
)
from app.modules.identity.repository import find_user
from app.modules.notifications.service import queue_notification
from app.modules.problem.service import _next_number
from app.modules.problem import problem_steps as ps
from app.platform import checklist as cl
from app.platform.audit.service import (
    get_entity_activity,
    write_audit_event,
)
from app.platform.events.schema import PlatformEvent
from app.platform.events.service import event_bus
from app.db.tables.records import records as R
from app.platform.records.repository import asc, desc, find_doc, find_docs, ilike, ne, nin, update_doc


ENTITY_TYPE = "problem"

# Canonical lifecycle order (forward skips are allowed).
STATE_ORDER = [
    "new",
    "under_investigation",
    "root_cause_identified",
    "known_error",
    "fix_planned",
    "monitoring",
    "resolved",
    "closed",
]

OPEN_STATES = [
    "new",
    "investigating",
    "under_investigation",
    "root_cause_identified",
    "known_error",
    "fix_planned",
    "monitoring",
]

# States that may fall back to active investigation without a formal
# reopen (a reopen from resolved/closed/cancelled has its own action).
BACK_TO_INVESTIGATION = {
    "root_cause_identified",
    "known_error",
    "fix_planned",
    "monitoring",
}

# Internal state -> employee-safe Known Issue status label.
PUBLIC_STATUS_MAP = {
    "new": "Investigating",
    "investigating": "Investigating",
    "under_investigation": "Investigating",
    "root_cause_identified": "Identified",
    "known_error": "Identified",
    "fix_planned": "Fix in Progress",
    "monitoring": "Monitoring",
    "resolved": "Resolved",
    "closed": "Resolved",
    "cancelled": "Resolved",
}

STATE_LABELS = {
    "new": "New",
    "investigating": "Under Investigation",
    "under_investigation": "Under Investigation",
    "root_cause_identified": "Root Cause Identified",
    "known_error": "Known Error",
    "fix_planned": "Fix Planned",
    "monitoring": "Monitoring",
    "resolved": "Resolved",
    "closed": "Closed",
    "cancelled": "Cancelled",
}

LINK_FIELDS = {
    "incident": "incident_numbers",
    "bug": "bug_numbers",
    "change": "change_numbers",
}


def normalize_state(state: str | None) -> str:
    if state == "investigating":
        return "under_investigation"

    return state or "new"


def allowed_transitions(problem: dict[str, Any]) -> list[str]:
    """Steps that can still be recorded (any order; HARD RULE 3).

    Kept for API compatibility. Nothing here is an ordering rule: every step
    not yet recorded is offered, and locks (evidence only) are reported by
    ``problem_steps.lock_reasons`` / the lifecycle endpoint.
    """

    steps = ps.problem_steps(problem)

    return [
        step
        for step in (*ps.PROBLEM_STEPS, *ps.PROBLEM_OUTCOMES)
        if step not in steps
    ]


def serialize_problem(document: dict[str, Any] | None):
    if document is None:
        return None

    result = dict(document)
    object_id = result.pop("_id", None)

    if object_id is not None:
        result["id"] = str(object_id)

    # A partial document leaves columns NULL; drop them so the response defaults apply (as a missing key did).
    for key in ("ci_keys", "incident_numbers", "bug_numbers", "change_numbers", "priority", "state"):
        if result.get(key) is None:
            result.pop(key, None)

    # Legacy documents store the title as short_description.
    result["title"] = result.get("title") or result.get(
        "short_description", ""
    )
    result["short_description"] = result.get("short_description") or result[
        "title"
    ]

    result["known_error"] = bool(
        result.get("known_error")
        or normalize_state(result.get("state")) == "known_error"
    )

    return result


async def _audit(
    number: str,
    *,
    action: str,
    actor: Any = None,
    changes: dict[str, Any] | None = None,
    body: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    meta = dict(metadata or {})

    if body:
        meta["body"] = body

    if actor is not None:
        meta.setdefault("author_name", actor.display_name)
        meta.setdefault("author_persona", actor.persona)

    await write_audit_event(
        entity_type=ENTITY_TYPE,
        entity_id=number,
        action=action,
        actor_id=actor.id if actor is not None else "system",
        changes=changes,
        metadata=meta,
    )


async def _emit(
    event_type: str,
    number: str,
    *,
    actor_id: str = "system",
    payload: dict[str, Any] | None = None,
) -> None:
    await event_bus.publish(
        PlatformEvent(
            event_type=event_type,
            source_module="problem",
            entity_type=ENTITY_TYPE,
            entity_id=number,
            actor_id=actor_id,
            payload=payload or {},
        )
    )


async def _notify_owner(
    problem: dict[str, Any],
    *,
    actor_id: str,
    event_type: str,
    title: str,
    message: str,
) -> None:
    owner = problem.get("owner_user_id")

    if not owner or owner == actor_id:
        return

    await queue_notification(
        event_type=event_type,
        severity=None,
        title=title,
        message=message,
        source_type=ENTITY_TYPE,
        source_id=problem["number"],
        channel="internal",
        target_type="user",
        target_key=owner,
    )


async def get_problem(number: str) -> dict[str, Any]:
    document = await q.get(await current_pg(), P, P.c.number == number)

    if document is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    return serialize_problem(document)


# ------------------------------------------------------------------
# List / overview
# ------------------------------------------------------------------

async def list_problems_full(
    *,
    search: str | None = None,
    state: str | None = None,
    priority: int | None = None,
    service: str | None = None,
    owner_user_id: str | None = None,
    assignment_group: str | None = None,
    known_error: bool | None = None,
    has_open_incidents: bool | None = None,
    has_bug: bool | None = None,
    has_change: bool | None = None,
    queue: str | None = None,
    user_id: str | None = None,
    skip: int = 0,
    limit: int = 25,
    sort: str = "updated",
    order: str = "desc",
) -> tuple[list[dict[str, Any]], int]:
    conds: list[Any] = []
    state_cond: Any = None
    priority_cond: Any = None
    owner_cond: Any = None
    known_error_cond: Any = None

    if queue == "my_problems" and user_id:
        owner_cond = P.c.owner_user_id == user_id
        state_cond = P.c.state.in_(OPEN_STATES)
    elif queue == "unassigned":
        owner_cond = P.c.owner_user_id.is_(None)
        state_cond = P.c.state.in_(OPEN_STATES)
    elif queue == "under_investigation":
        state_cond = P.c.state.in_(["new", "investigating", "under_investigation"])
    elif queue == "known_errors":
        known_error_cond = P.c.known_error.is_(True)
        state_cond = nin(P.c.state, ["closed", "cancelled"])
    elif queue == "awaiting_fix":
        state_cond = P.c.state.in_(["known_error", "fix_planned"])
    elif queue == "monitoring":
        state_cond = P.c.state == "monitoring"
    elif queue == "resolved":
        state_cond = P.c.state.in_(["resolved", "closed"])
    elif queue == "high_priority":
        priority_cond = P.c.priority.in_([1, 2])
        state_cond = P.c.state.in_(OPEN_STATES)

    if state:
        if state == "under_investigation":
            state_cond = P.c.state.in_(["investigating", "under_investigation"])
        else:
            state_cond = P.c.state == state

    if priority is not None:
        priority_cond = P.c.priority == priority

    if service:
        conds.append(
            or_(
                P.c.service == service,
                P.c.ci_keys.contains([service.upper()]),
            )
        )

    if owner_user_id:
        owner_cond = P.c.owner_user_id == owner_user_id

    if assignment_group:
        conds.append(P.c.assignment_group == assignment_group)

    if known_error is not None:
        if known_error:
            conds.append(or_(P.c.known_error.is_(True), P.c.state == "known_error"))
        else:
            known_error_cond = ne(P.c.known_error, True)
            state_cond = state_cond if state_cond is not None else ne(P.c.state, "known_error")

    empty_list = cast(literal([]), JSONB)

    if has_bug is not None:
        conds.append(
            and_(P.c.bug_numbers.is_not(None), P.c.bug_numbers != empty_list)
            if has_bug
            else or_(P.c.bug_numbers.is_(None), P.c.bug_numbers == empty_list)
        )

    if has_change is not None:
        conds.append(
            and_(P.c.change_numbers.is_not(None), P.c.change_numbers != empty_list)
            if has_change
            else or_(P.c.change_numbers.is_(None), P.c.change_numbers == empty_list)
        )

    if search:
        term = search.strip()

        conds.append(
            or_(
                ilike(P.c.number, term),
                ilike(P.c.short_description, term),
                ilike(P.c.title, term),
                ilike(P.c.description, term),
                ilike(P.c.root_cause, term),
                ilike(P.c.workaround, term),
                P.c.incident_numbers.contains([term.upper()]),
            )
        )

    for extra in (state_cond, priority_cond, owner_cond, known_error_cond):
        if extra is not None:
            conds.append(extra)

    sort_fields = {
        "updated": P.c.updated_at,
        "created": P.c.created_at,
        "priority": P.c.priority,
        "state": P.c.state,
    }

    column = sort_fields.get(sort, P.c.updated_at)
    ordering = asc(column) if order == "asc" else desc(column)

    pg = await current_pg()
    total = await q.count(pg, P, *conds)

    documents = await q.find(pg, P, *conds, order_by=ordering, offset=skip, limit=limit)

    items = [serialize_problem(document) for document in documents]

    await decorate_problems(items)
    await decorate_engineering(items)

    if has_open_incidents is True:
        items = [item for item in items if item["open_incident_count"] > 0]

    return items, total


async def decorate_problems(
    items: list[dict[str, Any]],
) -> None:
    """Resolve owner names and open-incident counts without N+1."""

    from app.db.base import InvalidId, object_id

    owner_ids = []

    for item in items:
        owner = item.get("owner_user_id")

        if owner:
            try:
                owner_ids.append(object_id(owner))
            except (InvalidId, TypeError):
                pass

    owners: dict[str, str] = {}

    if owner_ids:
        from app.db.tables.identity import users as users_table
        from app.modules.identity.repository import find_users

        for user in await find_users(
            users_table.c.id.in_([str(o) for o in owner_ids]), fields=["display_name"]
        ):
            owners[str(user["_id"])] = user.get("display_name", "")

    all_incidents = sorted(
        {
            number
            for item in items
            for number in item.get("incident_numbers", [])
        }
    )

    open_numbers: set[str] = set()

    if all_incidents:
        for record in await find_docs(
            R.c.number.in_(all_incidents),
            R.c.state.in_(["new", "in_progress", "on_hold"]),
            limit=len(all_incidents),
        ):
            open_numbers.add(record["number"])

    for item in items:
        item["owner_name"] = (
            owners.get(item.get("owner_user_id") or "")
            or item.get("owner_name")
        )
        item["open_incident_count"] = sum(
            1
            for number in item.get("incident_numbers", [])
            if number in open_numbers
        )


async def problems_overview() -> dict[str, int]:
    now = datetime.now(UTC)
    week_ago = now - timedelta(days=7)

    pg = await current_pg()

    open_state = P.c.state.in_(OPEN_STATES)
    is_known_error = or_(P.c.known_error.is_(True), P.c.state == "known_error")

    filters = {
        "open_problems": [open_state],
        "under_investigation": [P.c.state.in_(["new", "investigating", "under_investigation"])],
        "known_errors": [nin(P.c.state, ["closed", "cancelled"]), is_known_error],
        "high_priority": [open_state, P.c.priority.in_([1, 2])],
        "without_owner": [open_state, P.c.owner_user_id.is_(None)],
        "without_workaround": [
            nin(P.c.state, ["closed", "cancelled", "resolved"]),
            is_known_error,
            P.c.workaround.is_(None),
            P.c.public_workaround.is_(None),
        ],
        "awaiting_fix": [P.c.state.in_(["known_error", "fix_planned"])],
        "monitoring": [P.c.state == "monitoring"],
        "resolved_this_week": [P.c.resolved_at >= week_ago],
    }

    return {key: await q.count(pg, P, *conds) for key, conds in filters.items()}


# ------------------------------------------------------------------
# Create / update
# ------------------------------------------------------------------

async def create_problem_full(
    payload: Any,
    *,
    actor: Any,
    source_incidents: list[str] | None = None,
) -> dict[str, Any]:
    now = datetime.now(UTC)

    number = await _next_number(key="problem", prefix="PRB")

    owner_name = None

    if payload.owner_user_id:
        owner = await find_user(payload.owner_user_id)

        if owner is None or not owner.get("active", False):
            raise HTTPException(
                status_code=400,
                detail="Unknown or inactive problem owner",
            )

        owner_name = owner.get("display_name")

    document = {
        "number": number,
        "title": payload.title,
        "short_description": payload.title,
        "description": payload.description,
        "state": "new",
        "priority": payload.priority,
        "impact": getattr(payload, "impact", None),
        "urgency": getattr(payload, "urgency", None),
        "service": getattr(payload, "service", None),
        "category": getattr(payload, "category", None),
        "subcategory": getattr(payload, "subcategory", None),
        "owner_user_id": payload.owner_user_id,
        "owner_name": owner_name,
        "assignment_group": payload.assignment_group,
        "ci_keys": [],
        "business_impact": getattr(payload, "business_impact", None),
        "symptoms": getattr(payload, "symptoms", None),
        "scope": getattr(payload, "scope", None),
        "investigation_notes": getattr(payload, "investigation_notes", None),
        "root_cause": None,
        "workaround": None,
        "contributing_factors": [],
        "five_whys": [],
        "known_error": False,
        "incident_numbers": [],
        "bug_numbers": [],
        "change_numbers": [],
        "detected_at": getattr(payload, "detected_at", None) or now,
        "investigation_started_at": None,
        "root_cause_identified_at": None,
        "resolved_at": None,
        "closed_at": None,
        "created_by": actor.id,
        "created_at": now,
        "updated_at": now,
    }

    document = await q.insert(await current_pg(), P, document)

    source_text = (
        f" from {', '.join(source_incidents)}" if source_incidents else ""
    )

    await _audit(
        number,
        action="problem.created",
        actor=actor,
        changes={"state": {"old": None, "new": "new"}},
        body=f"Problem created{source_text}.",
    )

    await _emit(
        "problem.created",
        number,
        actor_id=actor.id,
        payload={"priority": payload.priority},
    )

    problem = serialize_problem(document)

    link_numbers = list(
        dict.fromkeys(
            (payload.incident_numbers or [])
            if hasattr(payload, "incident_numbers")
            else []
        )
    )

    if link_numbers:
        await link_records(
            problem,
            target_numbers=link_numbers,
            actor=actor,
        )

        problem = await get_problem(number)

    if payload.owner_user_id and payload.owner_user_id != actor.id:
        await _notify_owner(
            problem,
            actor_id=actor.id,
            event_type="problem.assigned",
            title=f"{number} assigned to you",
            message=f"{actor.display_name} made you owner of {number}: "
            f"{payload.title}",
        )

    return problem


INVESTIGATION_AUDIT_FIELDS = {
    "root_cause": "problem.root_cause_updated",
    "workaround": "problem.workaround_updated",
}


async def update_investigation(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    problem = await get_problem(number)

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        return problem

    now = datetime.now(UTC)

    if updates.get("five_whys") is not None:
        updates["five_whys"] = [
            entry if isinstance(entry, dict) else entry
            for entry in updates["five_whys"]
        ]

    if updates.pop("workaround_verified", None):
        updates["workaround_verified_at"] = now
        updates["workaround_verified_by"] = actor.id
        updates["workaround_verified_by_name"] = actor.display_name

    if "title" in updates:
        updates["short_description"] = updates["title"]

    updates["updated_at"] = now
    updates["updated_by"] = actor.id

    changes = {
        key: {"old": problem.get(key), "new": value}
        for key, value in updates.items()
        if key
        not in {"updated_at", "updated_by", "short_description"}
        and problem.get(key) != value
    }

    updated = await q.update_one(
        await current_pg(), P, P.c.number == number, set_=updates
    )

    if updated is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    if changes:
        # Preserve prior RCA / workaround text in the audit trail so
        # nothing important is silently overwritten.
        await _audit(
            number,
            action="problem.updated",
            actor=actor,
            changes=changes,
        )

        for field, event_type in INVESTIGATION_AUDIT_FIELDS.items():
            if field in changes:
                await _emit(
                    event_type,
                    number,
                    actor_id=actor.id,
                )

    return serialize_problem(updated)


# ------------------------------------------------------------------
# Status lifecycle
# ------------------------------------------------------------------

async def change_status(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    """Record (or un-record) a lifecycle step, in any order (HARD RULE 3).

    The only refusals are evidence locks (root cause for a known error; root
    cause and resolution summary to resolve). ``state`` is derived from the
    recorded steps.
    """

    problem = await get_problem(number)

    current = normalize_state(problem.get("state"))
    target = payload.state
    completed = getattr(payload, "completed", True)

    if target not in ps.PROBLEM_STATES or target == "new":
        raise HTTPException(
            status_code=400,
            detail=f"{STATE_LABELS.get(target, target)} is not a recordable step",
        )

    steps = ps.problem_steps(problem)
    now = datetime.now(UTC)

    if not completed:
        if target not in steps:
            return problem

        new_steps = cl.cleared(steps, target)
        updates: dict[str, Any] = {
            "steps": new_steps,
            "state": ps.derive_state(new_steps),
            "updated_at": now,
            "updated_by": actor.id,
        }
        for column in ps.STEP_TIMESTAMPS.get(target, ()):
            updates[column] = None
        if target == "known_error":
            updates["known_error"] = False
        action = "problem.updated"
        body = f"{STATE_LABELS.get(target, target)} step un-recorded."
    else:
        if target in steps:
            return problem  # already recorded: idempotent

        summary_override = (
            getattr(payload, "resolution_summary", None)
            if target == "resolved"
            else None
        )
        reasons = ps.lock_reasons(problem, summary_override)

        if target in reasons:
            raise HTTPException(status_code=400, detail=reasons[target])

        new_steps = cl.recorded(
            steps, target, now=now, actor_id=actor.id, note=payload.note
        )

        # Recording ordinary work resumes a problem that was cancelled.
        if target != "cancelled":
            new_steps = cl.cleared(new_steps, "cancelled")

        updates = {
            "steps": new_steps,
            "state": ps.derive_state(new_steps),
            "updated_at": now,
            "updated_by": actor.id,
        }

        if target == "cancelled":
            updates["cancelled_at"] = now
        elif "cancelled" in steps:
            updates["cancelled_at"] = None

        if target == "under_investigation" and not problem.get(
            "investigation_started_at"
        ):
            updates["investigation_started_at"] = now

        if target in {"root_cause_identified", "known_error"} and not problem.get(
            "root_cause_identified_at"
        ):
            updates["root_cause_identified_at"] = now

        if target == "known_error":
            updates["known_error"] = True

            if not problem.get("known_error_at"):
                updates["known_error_at"] = now
                updates["known_error_by"] = actor.id

        if target == "resolved":
            updates["resolved_at"] = now
            updates["resolved_by"] = actor.id

            for field in (
                "resolution_summary",
                "verification_method",
                "residual_risk",
            ):
                value = getattr(payload, field, None)

                if value:
                    updates[field] = value

        if target == "closed":
            updates["closed_at"] = now

        action = {
            "known_error": "problem.known_error",
            "resolved": "problem.resolved",
            "closed": "problem.closed",
            "cancelled": "problem.cancelled",
        }.get(target, "problem.updated")
        body = (
            f"Status changed to {STATE_LABELS.get(target, target)}."
            + (
                f" {payload.resolution_summary}"
                if target == "resolved" and payload.resolution_summary
                else ""
            )
        )

    new_state = updates["state"]

    updated = await q.update_one(
        await current_pg(),
        P,
        P.c.number == number,
        P.c.state == problem["state"],
        set_=updates,
    )

    if updated is None:
        raise HTTPException(
            status_code=409,
            detail="Problem was changed concurrently; reload and retry",
        )

    await _audit(
        number,
        action=action,
        actor=actor,
        changes={"state": {"old": current, "new": new_state}},
        body=body,
    )

    if payload.note:
        await add_problem_note(number, payload.note, actor=actor)

    await _emit(
        f"problem.{'status_changed' if action == 'problem.updated' else target}",
        number,
        actor_id=actor.id,
        payload={"from": current, "to": new_state, "step": target, "completed": completed},
    )

    await _sync_published_known_issue(serialize_problem(updated))

    if completed and target in {"known_error", "resolved", "closed"}:
        await _notify_owner(
            updated,
            actor_id=actor.id,
            event_type="problem.status_changed",
            title=(
                f"{number} is now {STATE_LABELS.get(target, target)}"
            ),
            message=(
                f"{actor.display_name} moved {number} to "
                f"{STATE_LABELS.get(target, target)}."
            ),
        )

    return serialize_problem(updated)


async def problem_lifecycle(number: str) -> dict[str, Any]:
    """The checklist view: steps, n / total done, locks with reasons, hints."""

    problem = await get_problem(number)
    return ps.lifecycle(problem)


async def _sync_published_known_issue(
    problem: dict[str, Any],
) -> None:
    """Keep the employee-facing Known Issue state honest."""

    known_error_number = problem.get("known_error_number")

    if not known_error_number:
        return

    state = normalize_state(problem.get("state"))

    await q.update_one(
        await current_pg(),
        KE,
        KE.c.number == known_error_number,
        set_={
            "public_status": PUBLIC_STATUS_MAP.get(state, "Investigating"),
            "active": state not in ("resolved", "closed", "cancelled"),
            "updated_at": datetime.now(UTC),
        },
    )


async def assign_problem(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    problem = await get_problem(number)

    updates: dict[str, Any] = {}
    changes: dict[str, Any] = {}

    if payload.owner_user_id is not None:
        if payload.owner_user_id == "":
            new_owner_id, new_owner_name = None, None
        else:
            owner = await find_user(payload.owner_user_id)

            if owner is None or not owner.get("active", False):
                raise HTTPException(
                    status_code=400,
                    detail="Unknown or inactive problem owner",
                )

            new_owner_id, new_owner_name = owner["id"], owner.get(
                "display_name"
            )

        if new_owner_id != problem.get("owner_user_id"):
            updates["owner_user_id"] = new_owner_id
            updates["owner_name"] = new_owner_name
            changes["owner_user_id"] = {
                "old": problem.get("owner_user_id"),
                "new": new_owner_id,
            }

    if (
        payload.assignment_group is not None
        and payload.assignment_group != problem.get("assignment_group")
    ):
        updates["assignment_group"] = payload.assignment_group or None
        changes["assignment_group"] = {
            "old": problem.get("assignment_group"),
            "new": updates["assignment_group"],
        }

    if not changes:
        return problem

    now = datetime.now(UTC)
    updates["updated_at"] = now
    updates["updated_by"] = actor.id

    updated = await q.update_one(
        await current_pg(), P, P.c.number == number, set_=updates
    )

    await _audit(
        number,
        action="problem.assigned",
        actor=actor,
        changes=changes,
        body=(
            "Ownership updated"
            + (f": {payload.reason}" if payload.reason else ".")
        ),
        metadata={
            "previous_owner_name": problem.get("owner_name"),
            "new_owner_name": updates.get("owner_name"),
        },
    )

    await _emit("problem.assigned", number, actor_id=actor.id)

    new_owner = updates.get("owner_user_id")

    if new_owner and new_owner != actor.id:
        await queue_notification(
            event_type="problem.assigned",
            severity=None,
            title=f"{number} assigned to you",
            message=(
                f"{actor.display_name} made you owner of {number}: "
                f"{problem.get('title', '')}"
            ),
            source_type=ENTITY_TYPE,
            source_id=number,
            channel="internal",
            target_type="user",
            target_key=new_owner,
        )

    return serialize_problem(updated)


async def add_problem_note(
    number: str,
    body: str,
    *,
    actor: Any,
) -> None:
    await get_problem(number)

    await _audit(
        number,
        action="problem.internal_note",
        actor=actor,
        body=body,
        metadata={"visibility": "internal"},
    )

    await q.update_one(
        await current_pg(),
        P,
        P.c.number == number,
        set_={
            "updated_at": datetime.now(UTC),
            "last_investigation_note_at": datetime.now(UTC),
        },
    )


# ------------------------------------------------------------------
# Linking
# ------------------------------------------------------------------

async def link_records(
    problem: dict[str, Any],
    *,
    target_numbers: list[str],
    actor: Any,
) -> dict[str, Any]:
    """Link incident-family records (INC/BUG/CHG) to a problem.

    Idempotent: re-linking an already linked record is a no-op. A
    record linked to a different problem is rejected.
    """

    number = problem["number"]

    linked: list[str] = []

    for target in dict.fromkeys(target_numbers):
        record = await find_doc(
            R.c.number == target,
            R.c.record_type == "incident",
        )

        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"Record {target} not found",
            )

        existing_problem = record.get("problem_number")

        if existing_problem and existing_problem != number:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{target} is already linked to {existing_problem}; "
                    "unlink it first"
                ),
            )

        request_type = record.get("request_type") or "incident"
        field = LINK_FIELDS.get(request_type, "incident_numbers")

        if target in (problem.get(field) or []) and existing_problem:
            continue  # already fully linked

        await q.update_one(
            await current_pg(),
            P,
            P.c.number == number,
            add_to_set={field: target},
            set_={"updated_at": datetime.now(UTC)},
        )

        await update_doc(
            R.c.number == target,
            set_={"problem_number": number},
        )

        linked.append(target)

        label = request_type.replace("_", " ").title()

        await _audit(
            number,
            action="problem.linked",
            actor=actor,
            body=f"{label} {target} linked to this problem.",
            metadata={"target": target, "target_type": request_type},
        )

        await write_audit_event(
            entity_type="incident",
            entity_id=target,
            action="incident.linked",
            actor_id=actor.id,
            metadata={
                "body": f"Linked to problem {number}.",
                "author_name": actor.display_name,
                "problem_number": number,
            },
        )

        await _emit(
            f"problem.{request_type}_linked",
            number,
            actor_id=actor.id,
            payload={"target": target},
        )

    if linked:
        await _notify_owner(
            problem,
            actor_id=actor.id,
            event_type="problem.incident_linked",
            title=f"Records linked to {number}",
            message=(
                f"{actor.display_name} linked {', '.join(linked)} to "
                f"{number}."
            ),
        )

    return await get_problem(number)


async def unlink_record(
    problem: dict[str, Any],
    *,
    target: str,
    actor: Any,
) -> dict[str, Any]:
    number = problem["number"]

    field = None

    for candidate in LINK_FIELDS.values():
        if target in (problem.get(candidate) or []):
            field = candidate
            break

    if field is None:
        raise HTTPException(
            status_code=404,
            detail=f"{target} is not linked to {number}",
        )

    await q.update_one(
        await current_pg(),
        P,
        P.c.number == number,
        pull={field: target},
        set_={"updated_at": datetime.now(UTC)},
    )

    await update_doc(
        R.c.number == target,
        R.c.problem_number == number,
        set_={"problem_number": None},
    )

    await _audit(
        number,
        action="problem.unlinked",
        actor=actor,
        body=f"{target} unlinked from this problem.",
        metadata={"target": target},
    )

    await write_audit_event(
        entity_type="incident",
        entity_id=target,
        action="incident.unlinked",
        actor_id=actor.id,
        metadata={
            "body": f"Unlinked from problem {number}.",
            "author_name": actor.display_name,
        },
    )

    return await get_problem(number)


# ------------------------------------------------------------------
# Known error / known issue publication
# ------------------------------------------------------------------

async def mark_known_error(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    problem = await get_problem(number)

    root_cause = (
        payload.root_cause or problem.get("root_cause") or ""
    ).strip()

    if not root_cause:
        raise HTTPException(
            status_code=400,
            detail=(
                "A root cause summary is required before marking a "
                "problem as a Known Error"
            ),
        )

    already_known_error = problem.get("known_error") or normalize_state(
        problem.get("state")
    ) in {"known_error", "fix_planned", "monitoring"}

    updates: dict[str, Any] = {"root_cause": root_cause}

    if already_known_error:
        # Later-stage problems keep their state; just refresh the
        # known-error attributes.
        updates["known_error"] = True

        if payload.known_error_summary:
            updates["known_error_summary"] = payload.known_error_summary

        if payload.workaround:
            updates["workaround"] = payload.workaround

        await q.update_one(
            await current_pg(), P, P.c.number == number, set_=updates
        )

        return await get_problem(number)

    if payload.known_error_summary:
        updates["known_error_summary"] = payload.known_error_summary

    if payload.workaround:
        updates["workaround"] = payload.workaround

    await q.update_one(
        await current_pg(), P, P.c.number == number, set_=updates
    )

    problem = await get_problem(number)

    from app.modules.problem.schema import ProblemStatusChange

    return await change_status(
        number,
        ProblemStatusChange(state="known_error"),
        actor=actor,
    )


async def publish_known_issue(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    """Publish an employee-safe Known Issue for a known-error problem.

    Only the explicitly supplied public fields ever reach the
    employee-facing record - internal RCA and notes stay internal.
    """

    problem = await get_problem(number)

    if not problem.get("known_error"):
        raise HTTPException(
            status_code=400,
            detail=(
                "Only problems marked as Known Error can be published "
                "to Known Issues"
            ),
        )

    now = datetime.now(UTC)
    state = normalize_state(problem.get("state"))

    service = (
        payload.service
        or problem.get("service")
        or (problem.get("ci_keys") or [None])[0]
    )

    safe_fields = {
        "title": payload.public_title,
        "symptoms": payload.public_summary,
        "workaround": payload.public_workaround or "",
        # Never copy the internal root cause into the public record.
        "root_cause": None,
        "ci_keys": [service.upper()] if service else [],
        "active": state not in ("resolved", "closed", "cancelled"),
        "public_status": PUBLIC_STATUS_MAP.get(state, "Identified"),
        "updated_at": now,
        "updated_by": actor.id,
    }

    known_error_number = problem.get("known_error_number")

    pg = await current_pg()

    if known_error_number:
        await q.update_one(
            pg, KE, KE.c.number == known_error_number, set_=safe_fields
        )
    else:
        known_error_number = await _next_number(
            key="known_error", prefix="KEDB"
        )

        await q.insert(
            pg,
            KE,
            {
                "number": known_error_number,
                "problem_number": number,
                **safe_fields,
                "created_by": actor.id,
                "created_at": now,
            },
        )

    await q.update_one(
        pg,
        P,
        P.c.number == number,
        set_={
            "known_error_number": known_error_number,
            "public_title": payload.public_title,
            "public_summary": payload.public_summary,
            "public_workaround": payload.public_workaround,
            "published_at": now,
            "published_by": actor.id,
            "updated_at": now,
        },
    )

    await _audit(
        number,
        action="problem.published",
        actor=actor,
        body=(
            f"Published to Known Issues as {known_error_number}: "
            f"{payload.public_title}"
        ),
        metadata={"known_error_number": known_error_number},
    )

    await _emit(
        "known_issue.published",
        number,
        actor_id=actor.id,
        payload={"known_error_number": known_error_number},
    )

    return await get_problem(number)


async def unpublish_known_issue(
    number: str,
    *,
    actor: Any,
) -> dict[str, Any]:
    problem = await get_problem(number)

    known_error_number = problem.get("known_error_number")

    if not known_error_number:
        raise HTTPException(
            status_code=400,
            detail="This problem is not published to Known Issues",
        )

    pg = await current_pg()

    await q.delete(pg, KE, KE.c.number == known_error_number)

    await q.delete(pg, KF, KF.c.issue_number == known_error_number)

    await q.update_one(
        pg,
        P,
        P.c.number == number,
        set_={
            "known_error_number": None,
            "published_at": None,
            "published_by": None,
            "updated_at": datetime.now(UTC),
        },
    )

    await _audit(
        number,
        action="problem.unpublished",
        actor=actor,
        body=f"Known Issue {known_error_number} unpublished.",
    )

    return await get_problem(number)


# ------------------------------------------------------------------
# Resolve / reopen / create-from-incidents
# ------------------------------------------------------------------

async def resolve_problem(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    updates = {
        "resolution_summary": payload.resolution_summary,
    }

    if payload.permanent_fix:
        updates["permanent_fix"] = payload.permanent_fix

    if payload.verification_method:
        updates["verification_method"] = payload.verification_method

    if payload.residual_risk:
        updates["residual_risk"] = payload.residual_risk

    await q.update_one(
        await current_pg(), P, P.c.number == number, set_=updates
    )

    from app.modules.problem.schema import ProblemStatusChange

    return await change_status(
        number,
        ProblemStatusChange(
            state="resolved",
            resolution_summary=payload.resolution_summary,
            verification_method=payload.verification_method,
            residual_risk=payload.residual_risk,
        ),
        actor=actor,
    )


async def reopen_problem(
    number: str,
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    problem = await get_problem(number)

    current = normalize_state(problem.get("state"))

    # Reopening is allowed whenever work after investigation has been recorded
    # (resolved, closed, cancelled, or later steps); it is an un-record.
    steps = ps.problem_steps(problem)

    if not any(step in steps for step in ps.REOPEN_CLEARS):
        raise HTTPException(
            status_code=400,
            detail="Nothing to reopen: no step after investigation has been recorded",
        )

    now = datetime.now(UTC)

    # Previous RCA and resolution data are preserved on the document
    # and in the audit trail.
    reopened_steps = cl.recorded(
        cl.cleared(steps, *ps.REOPEN_CLEARS),
        "under_investigation",
        now=now,
        actor_id=actor.id,
        note=payload.reason,
    )

    updated = await q.update_one(
        await current_pg(),
        P,
        P.c.number == number,
        set_={
            "state": ps.derive_state(reopened_steps),
            "steps": reopened_steps,
            "cancelled_at": None,
            "closed_at": None,
            "reopened_at": now,
            "reopened_by": actor.id,
            "reopen_reason": payload.reason,
            "updated_at": now,
            "updated_by": actor.id,
        },
    )

    await _audit(
        number,
        action="problem.reopened",
        actor=actor,
        changes={"state": {"old": current, "new": "under_investigation"}},
        body=f"Problem reopened: {payload.reason}",
    )

    await _emit("problem.reopened", number, actor_id=actor.id)

    problem = serialize_problem(updated)

    await _sync_published_known_issue(problem)

    await _notify_owner(
        problem,
        actor_id=actor.id,
        event_type="problem.reopened",
        title=f"{number} reopened",
        message=f"{actor.display_name} reopened {number}: {payload.reason}",
    )

    return problem


async def create_from_incidents(
    payload: Any,
    *,
    actor: Any,
) -> dict[str, Any]:
    numbers = list(dict.fromkeys(payload.incident_numbers))

    records = []

    for target in numbers:
        record = await find_doc(
            R.c.number == target,
            R.c.record_type == "incident",
        )

        if record is None:
            raise HTTPException(
                status_code=404, detail=f"Record {target} not found"
            )

        if record.get("problem_number"):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{target} is already linked to "
                    f"{record['problem_number']}"
                ),
            )

        records.append(record)

    def unanimous(field: str):
        values = {
            record.get(field) for record in records if record.get(field)
        }

        return values.pop() if len(values) == 1 else None

    title = payload.title or unanimous("short_description")

    if not title:
        raise HTTPException(
            status_code=400,
            detail=(
                "The selected incidents have different subjects - "
                "provide a problem title"
            ),
        )

    from app.modules.problem.schema import ProblemCreateFull

    create_payload = ProblemCreateFull(
        title=title,
        description=payload.description
        or records[0].get("description"),
        priority=payload.priority
        or min(record.get("priority", 4) for record in records),
        service=payload.service,
        category=payload.category or unanimous("category"),
        owner_user_id=payload.owner_user_id,
        assignment_group=payload.assignment_group
        or unanimous("assignment_group"),
        symptoms="\n".join(
            f"{record['number']}: {record.get('short_description', '')}"
            for record in records
        ),
        incident_numbers=numbers,
    )

    return await create_problem_full(
        create_payload,
        actor=actor,
        source_incidents=numbers,
    )


# ------------------------------------------------------------------
# Detail / activity
# ------------------------------------------------------------------

def _record_summary(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": record["number"],
        "request_type": record.get("request_type") or "incident",
        "short_description": record.get("short_description", ""),
        "state": record.get("state", ""),
        "priority": record.get("priority"),
        "requester_name": record.get("requester_name")
        or record.get("caller"),
        "updated_at": record.get("updated_at"),
    }


ACTIVE_WORK_ITEM_STATUSES = (
    "backlog",
    "todo",
    "in_progress",
    "in_review",
    "in_qa",
    "qa_failed",
    "blocked",
)


def derive_fix_status(
    problem: dict[str, Any],
    changes: list[dict[str, Any]],
    work_items: list[dict[str, Any]] | None = None,
) -> str:
    """Derived at read time from linked CHG tickets AND (since DB08)
    linked delivery work items — never stored, so no persistent
    "fix status changed" activity exists by design.

    Aggregation rule (existing vocabulary only):
      - no linked changes and no linked work items →
        fix_identified when a permanent fix is recorded, else none;
      - implemented only when EVERY linked CHG is resolved/closed AND
        EVERY linked work item is done (cancelled items are ignored)
        — one finished item never marks a multi-fix problem done;
      - in_progress when any CHG is in_progress/on_hold or any work
        item is in_progress/in_review/in_qa/qa_failed/blocked (the
        vocabulary has no "blocked" or QA value, so blocked or
        in-verification engineering reports in_progress);
      - otherwise change_requested (fix work exists but has not
        started: new CHGs, backlog/todo items).
    """

    items = [
        item
        for item in (work_items or [])
        if item.get("status") != "cancelled"
    ]

    if not changes and not items:
        return "fix_identified" if problem.get("permanent_fix") else "none"

    change_states = [change.get("state") for change in changes]
    item_states = [item.get("status") for item in items]

    changes_done = all(
        state in ("resolved", "closed") for state in change_states
    )
    items_done = all(state == "done" for state in item_states)

    if changes_done and items_done:
        return "implemented"

    if any(
        state in ("in_progress", "on_hold") for state in change_states
    ) or any(
        state in ("in_progress", "in_review", "in_qa", "qa_failed", "blocked")
        for state in item_states
    ):
        return "in_progress"

    return "change_requested"


async def decorate_engineering(
    items: list[dict[str, Any]],
) -> None:
    """Attach compact linked-work-item counts to each problem (list
    views); the relation source is the DB04 bridge (item_links)."""

    numbers = [item["number"] for item in items if item.get("number")]

    if not numbers:
        return

    pg = await current_pg()

    links = await q.find(
        pg,
        item_links,
        item_links.c.itsm_record_type == "problem",
        item_links.c.itsm_record_number.in_(numbers),
        limit=1000,
    )

    keys = list({link["work_item_key"] for link in links})
    statuses: dict[str, str] = {}

    if keys:
        for document in await q.find(
            pg,
            delivery_items,
            delivery_items.c.key.in_(keys),
            limit=len(keys),
        ):
            statuses[document["key"]] = document.get("status", "")

    keys_by_number: dict[str, list[str]] = {}
    for link in links:
        keys_by_number.setdefault(
            link["itsm_record_number"], []
        ).append(link["work_item_key"])

    for item in items:
        item_keys = keys_by_number.get(item.get("number", ""), [])
        states = [
            statuses[key] for key in item_keys if key in statuses
        ]

        item["engineering"] = {
            "total": len(states),
            "active": sum(
                1
                for state in states
                if state in ACTIVE_WORK_ITEM_STATUSES
            ),
            "blocked": sum(1 for state in states if state == "blocked"),
            "done": sum(1 for state in states if state == "done"),
            "keys": item_keys[:5],
        }


async def problem_detail(
    number: str,
) -> dict[str, Any]:
    problem = await get_problem(number)

    all_numbers = (
        (problem.get("incident_numbers") or [])
        + (problem.get("bug_numbers") or [])
        + (problem.get("change_numbers") or [])
    )

    records: dict[str, dict[str, Any]] = {}

    if all_numbers:
        for record in await find_docs(
            R.c.number.in_(all_numbers),
            limit=len(all_numbers),
        ):
            records[record["number"]] = record

    def summaries(numbers: list[str]) -> list[dict[str, Any]]:
        return [
            _record_summary(records[value])
            for value in numbers
            if value in records
        ]

    incidents = summaries(problem.get("incident_numbers") or [])
    bugs = summaries(problem.get("bug_numbers") or [])
    changes = summaries(problem.get("change_numbers") or [])

    await decorate_problems([problem])
    await decorate_engineering([problem])

    # Linked engineering work (DB08): read from the DB04 bridge and
    # fold the work-item states into the derived fix status.
    from app.modules.delivery.bridge import (
        engineering_summary_for_record,
    )

    engineering = await engineering_summary_for_record(
        number
    )

    problem["fix_status"] = derive_fix_status(
        problem, changes, engineering["items"]
    )

    return {
        "problem": problem,
        "incidents": incidents,
        "bugs": bugs,
        "changes": changes,
        "allowed_transitions": allowed_transitions(problem),
        "lifecycle": ps.lifecycle(problem),
        "engineering": engineering,
    }


async def problem_activity(
    number: str,
) -> list[dict[str, Any]]:
    await get_problem(number)

    entries = await get_entity_activity(
        entity_type=ENTITY_TYPE,
        entity_id=number,
    )

    actors = await resolve_actor_names(
        {entry.get("actor_id", "") for entry in entries},
    )

    return [to_agent_activity(entry, actors) for entry in entries]


# ------------------------------------------------------------------
# Startup
# ------------------------------------------------------------------

async def ensure_problem_setup() -> None:
    # Problem and known-error indexes: app/db/tables/problem_mi.py (PostgreSQL)

    # records.problem_number index: app/db/tables/records.py (PostgreSQL)

    # Problem managers: publication / closure / reopen authority.
    from app.modules.identity.repository import add_role_permissions

    await add_role_permissions("service_agent", ["problems.read"])
