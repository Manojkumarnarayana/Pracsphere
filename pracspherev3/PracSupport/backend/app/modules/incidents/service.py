from datetime import UTC, datetime
from typing import Any

from sqlalchemy import or_

from app.modules.customers.assignment_rules.service import (
    apply_assignment_rules,
)
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.sla import nullable_set, sla_instances
from app.modules.sla import engine as sla_engine
from app.modules.sla.service import apply_pause_condition

from app.modules.incidents.schema import (
    IncidentCreate,
    IncidentUpdate,
)
from app.platform.audit.service import (
    get_entity_activity,
    write_audit_event,
)
from app.platform.events.schema import PlatformEvent
from app.platform.events.service import event_bus
from app.platform.numbering.service import next_number
from app.db.tables.records import records as R
from app.platform.records.repository import (
    data_text,
    ilike,
    priority_eq,
    create_record,
    get_record,
    list_records,
    update_record,
)


RECORD_TYPE = "incident"


# request_type -> (numbering sequence, number prefix). Bug and change
# tickets share the incident record family but get their own visible
# numbering series.
REQUEST_TYPE_NUMBERING = {
    "incident": ("incident", "INC"),
    "bug": ("bug", "BUG"),
    "change": ("change_request", "CHG"),
}


def calculate_priority(
    impact: int,
    urgency: int,
) -> int:
    matrix = {
        (1, 1): 1,
        (1, 2): 2,
        (1, 3): 3,
        (2, 1): 2,
        (2, 2): 3,
        (2, 3): 4,
        (3, 1): 3,
        (3, 2): 4,
        (3, 3): 4,
    }

    return matrix[(impact, urgency)]


async def create_incident(
    payload: IncidentCreate,
    *,
    actor_id: str = "system",
    number: str | None = None,
) -> dict[str, Any]:
    """Create an incident-family record.

    ``number`` overrides the generated sequence number; the portal's
    revision workflow uses it to mint derived numbers such as
    ``CHG0000124-V2``. Callers passing it own uniqueness.
    """
    now = datetime.now(UTC)

    if number is None:
        sequence, prefix = REQUEST_TYPE_NUMBERING.get(
            payload.request_type,
            REQUEST_TYPE_NUMBERING["incident"],
        )

        number = await next_number(
            sequence=sequence,
            prefix=prefix,
            width=7,
        )

    # An explicitly chosen priority (change requests pick P1-P4
    # directly) wins over the impact x urgency matrix; the source
    # marker lets the portal tell "requester chose this" apart from
    # "matrix default" (legacy records show "Not set").
    if payload.priority is not None:
        priority = payload.priority
    else:
        priority = calculate_priority(
            payload.impact,
            payload.urgency,
        )

    document: dict[str, Any] = {
        "number": number,
        "record_type": RECORD_TYPE,
        "request_type": payload.request_type,
        "short_description": payload.short_description,
        "description": payload.description,
        "caller": payload.caller,
        "category": payload.category,
        "subcategory": payload.subcategory,
        "state": "new",
        "impact": payload.impact,
        "urgency": payload.urgency,
        "priority": priority,
        "priority_source": (
            "requester" if payload.priority is not None else None
        ),
        "assignment_group": payload.assignment_group,
        "assigned_to": payload.assigned_to,
        "channel": payload.channel,
        "active": True,
        "resolution_notes": None,

        "customer_organization_id": payload.customer_organization_id,
        "contact_id": payload.contact_id,
        "requested_for_user_id": payload.requested_for_user_id,
        "source_persona": payload.source_persona,
        "queue_key": payload.queue_key,
        "service_tier": payload.service_tier,

        "custom_fields": payload.custom_fields,

        "created_by": actor_id,
        "updated_by": actor_id,
        "created_at": now,
        "updated_at": now,
        "resolved_at": None,
        "closed_at": None,
    }

    # Automatic routing only fills fields that were not explicitly supplied.
    assignment = await apply_assignment_rules(
        document,
    )

    if not document.get("assignment_group"):
        document["assignment_group"] = assignment.get("assignment_group")

    if not document.get("queue_key"):
        document["queue_key"] = assignment.get("queue_key")

    if assignment.get("assignment_rule_id"):
        document["assignment_rule_id"] = assignment["assignment_rule_id"]
        document["assignment_rule_name"] = assignment.get("assignment_rule_name")

    incident = await create_record(
        document,
    )

    # Batch B: the SLA engine owns targets, due dates and timers.
    await sla_engine.start_slas(
        incident,
        actor_id=actor_id,
    )

    refreshed = await get_record(
        incident["number"],
        RECORD_TYPE,
    )

    if refreshed is not None:
        incident = refreshed

    await write_audit_event(
        entity_type=RECORD_TYPE,
        entity_id=number,
        action="incident.created",
        actor_id=actor_id,
        changes={
            "state": {
                "old": None,
                "new": "new",
            },
            "priority": {
                "old": None,
                "new": priority,
            },
            "queue_key": {
                "old": None,
                "new": incident.get("queue_key"),
            },
        },
    )

    await event_bus.publish(
        PlatformEvent(
            event_type="incident.created",
            source_module="incidents",
            entity_type=RECORD_TYPE,
            entity_id=number,
            actor_id=actor_id,
            payload={
                "number": number,
                "priority": priority,
                "state": "new",
                "queue_key": incident.get("queue_key"),
                "customer_organization_id": incident.get(
                    "customer_organization_id"
                ),
            },
        )
    )

    return incident


async def get_incident(
    identifier: str,
) -> dict[str, Any] | None:
    return await get_record(
        identifier,
        RECORD_TYPE,
    )


async def list_incidents(
    *,
    state: str | None = None,
    priority: int | None = None,
    assigned_to: str | None = None,
    assignment_group: str | None = None,
    customer_organization_id: str | None = None,
    requested_for_user_id: str | None = None,
    queue_key: str | None = None,
    search: str | None = None,
    include_inactive: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[dict[str, Any]], int]:
    conditions: list[Any] = [
        R.c.record_type == RECORD_TYPE,
    ]

    if not include_inactive:
        conditions.append(R.c.active.is_(True))

    if state:
        conditions.append(R.c.state == state)

    if priority is not None:
        conditions.append(priority_eq(priority))

    if assigned_to:
        conditions.append(R.c.assigned_to == assigned_to)

    if assignment_group:
        conditions.append(R.c.assignment_group == assignment_group)

    if customer_organization_id:
        conditions.append(R.c.customer_organization_id == customer_organization_id)

    if requested_for_user_id:
        conditions.append(R.c.requested_for_user_id == requested_for_user_id)

    if queue_key:
        conditions.append(R.c.queue_key == queue_key)

    if search:
        text = search.strip()

        conditions.append(
            or_(
                ilike(R.c.number, text),
                ilike(R.c.short_description, text),
                ilike(R.c.description, text),
                ilike(data_text("caller"), text),
            )
        )

    return await list_records(
        conditions,
        skip=skip,
        limit=limit,
    )


async def update_incident(
    identifier: str,
    payload: IncidentUpdate,
    *,
    actor_id: str = "system",
    priority_source: str | None = None,
) -> dict[str, Any]:
    """Update an incident-family record.

    ``priority_source`` stamps who explicitly decided the resulting
    priority ("requester" / "reviewer") whenever this update carries
    one, so the portal can tell explicit choices from matrix defaults.
    """
    existing = await get_incident(
        identifier,
    )

    if existing is None:
        raise KeyError("Incident not found")

    updates = payload.model_dump(
        exclude_unset=True
    )

    if not updates:
        return existing

    impact = int(
        updates.get(
            "impact",
            existing["impact"],
        )
    )

    urgency = int(
        updates.get(
            "urgency",
            existing["urgency"],
        )
    )

    # A caller passing priority=None means "no explicit choice" -
    # never write a null priority onto the record.
    if "priority" in updates and updates["priority"] is None:
        del updates["priority"]

    # An explicit priority in the update wins; otherwise changed
    # severity inputs re-derive it through the shared matrix.
    if "priority" not in updates and (
        "impact" in updates or "urgency" in updates
    ):
        updates["priority"] = calculate_priority(
            impact,
            urgency,
        )

    if priority_source is not None and "priority" in updates:
        updates["priority_source"] = priority_source

    new_state = updates.get(
        "state",
        existing["state"],
    )

    resolution_notes = updates.get(
        "resolution_notes",
        existing.get("resolution_notes"),
    )

    if (
        new_state in {"resolved", "closed"}
        and
        not (
            resolution_notes
            and
            resolution_notes.strip()
        )
    ):
        raise ValueError(
            "Resolution notes are required before resolving or closing an incident."
        )

    now = datetime.now(UTC)

    updates["updated_at"] = now
    updates["updated_by"] = actor_id

    if new_state == "resolved" and existing.get("resolved_at") is None:
        updates["resolved_at"] = now

    if new_state == "closed" and existing.get("closed_at") is None:
        updates["closed_at"] = now

    if new_state in {"resolved", "closed"}:
        # Legacy Batch-07 instances (status field); Batch B instances
        # are completed by the engine below, preserving breach history.
        await q.update(
            await current_pg(),
            sla_instances,
            sla_instances.c.record_number == existing["number"],
            sla_instances.c.status == "running",
            **nullable_set(sla_instances, {
                "status": "completed",
                "completed_at": now,
            }),
        )

    if (
        existing.get("state") in {"resolved", "closed"}
        and
        new_state not in {"resolved", "closed"}
    ):
        updates["resolved_at"] = None
        updates["closed_at"] = None

    changes: dict[str, Any] = {}

    for key, new_value in updates.items():
        if key in {"updated_at", "updated_by"}:
            continue

        old_value = existing.get(key)

        if old_value != new_value:
            changes[key] = {
                "old": old_value,
                "new": new_value,
            }

    incident = await update_record(
        identifier,
        RECORD_TYPE,
        updates,
    )

    if incident is None:
        raise KeyError("Incident not found")

    await apply_pause_condition(
        record_number=incident["number"],
        state=incident["state"],
        actor_id=actor_id,
    )

    if "state" in changes:
        if incident["state"] in {"resolved", "closed"}:
            await sla_engine.complete_resolution(
                incident,
                actor_id=actor_id,
            )
        elif incident["state"] == "cancelled":
            await sla_engine.cancel_slas(
                incident,
                actor_id=actor_id,
            )
        else:
            await sla_engine.evaluate_pause_state(
                incident,
                actor_id=actor_id,
            )

    await write_audit_event(
        entity_type=RECORD_TYPE,
        entity_id=incident["number"],
        action="incident.updated",
        actor_id=actor_id,
        changes=changes,
    )

    await event_bus.publish(
        PlatformEvent(
            event_type="incident.updated",
            source_module="incidents",
            entity_type=RECORD_TYPE,
            entity_id=incident["number"],
            actor_id=actor_id,
            payload={
                "changes": changes,
                "state": incident["state"],
                "priority": incident["priority"],
            },
        )
    )

    return incident


async def cancel_incident(
    identifier: str,
    *,
    actor_id: str = "system",
) -> dict[str, Any]:
    existing = await get_incident(
        identifier,
    )

    if existing is None:
        raise KeyError("Incident not found")

    now = datetime.now(UTC)

    incident = await update_record(
        identifier,
        RECORD_TYPE,
        {
            "active": False,
            "state": "cancelled",
            "sla_status": "cancelled",
            "updated_at": now,
            "updated_by": actor_id,
        },
    )

    if incident is None:
        raise KeyError("Incident not found")

    await q.update(
        await current_pg(),
        sla_instances,
        sla_instances.c.record_number == incident["number"],
        sla_instances.c.status == "running",
        **nullable_set(sla_instances, {
            "status": "cancelled",
            "completed_at": now,
        }),
    )

    await sla_engine.cancel_slas(
        incident,
        actor_id=actor_id,
    )

    await write_audit_event(
        entity_type=RECORD_TYPE,
        entity_id=incident["number"],
        action="incident.cancelled",
        actor_id=actor_id,
        changes={
            "active": {
                "old": existing.get("active"),
                "new": False,
            },
            "state": {
                "old": existing.get("state"),
                "new": "cancelled",
            },
        },
    )

    return incident


async def get_incident_activity(
    identifier: str,
):
    incident = await get_incident(
        identifier,
    )

    if incident is None:
        raise KeyError("Incident not found")

    return await get_entity_activity(
        entity_type=RECORD_TYPE,
        entity_id=incident["number"],
    )