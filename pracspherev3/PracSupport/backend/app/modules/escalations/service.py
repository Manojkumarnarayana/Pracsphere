"""Request escalations: SLA, functional, management and user-requested.

Escalation records live in the ``request_escalations`` collection and
are the truth behind the Batch A ``escalated`` flag on records (the
flag stays in sync so queue filters remain cheap).
"""

from datetime import UTC, datetime
from typing import Any

from app.db.base import is_object_id
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.support_ops import request_escalations as E
from app.modules.notifications.service import queue_notification
from app.platform.audit.service import write_audit_event
from app.db.tables.records import records as R
from app.platform.records.repository import update_doc


OPEN_STATUSES = ["open", "acknowledged"]

TYPE_LABELS = {
    "sla": "SLA escalation",
    "functional": "Functional escalation",
    "management": "Management escalation",
    "user": "Requester escalation",
}


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def serialize(document: dict[str, Any] | None):
    if document is None:
        return None

    result = dict(document)
    object_id = result.pop("_id", None)

    if object_id is not None:
        result["id"] = str(object_id)

    return result


async def _sync_escalated_flag(record_number: str) -> None:
    open_count = await q.count(
        await current_pg(),
        E,
        E.c.record_number == record_number,
        E.c.status.in_(OPEN_STATUSES),
    )

    await update_doc(
        R.c.number == record_number,
        set_={"escalated": open_count > 0},
    )



async def create_escalation(
    record: dict[str, Any],
    *,
    escalation_type: str,
    reason: str,
    source: str,
    escalated_by: str,
    escalated_by_name: str | None = None,
    escalated_to_user: str | None = None,
    escalated_to_user_name: str | None = None,
    escalated_to_team: str | None = None,
    level: int = 1,
    urgency: str | None = None,
    notes: str | None = None,
    sla_type: str | None = None,
    dedupe_key: str | None = None,
    notify_user_ids: list[str] | None = None,
    now: datetime | None = None,
) -> dict[str, Any] | None:
    """Create an escalation; returns None if the dedupe key already
    exists (idempotent automatic escalations)."""

    now = _now(now)

    document: dict[str, Any] = {
        "record_number": record["number"],
        "record_type": record.get("record_type", "incident"),
        "type": escalation_type,
        "status": "open",
        "reason": reason,
        "source": source,
        "level": level,
        "urgency": urgency,
        "notes": notes,
        "sla_type": sla_type,
        "escalated_by": escalated_by,
        "escalated_by_name": escalated_by_name,
        "escalated_to_user": escalated_to_user,
        "escalated_to_user_name": escalated_to_user_name,
        "escalated_to_team": escalated_to_team,
        "acknowledged_by": None,
        "acknowledged_at": None,
        "resolved_by": None,
        "resolved_at": None,
        "resolution": None,
        "created_at": now,
        "updated_at": now,
    }

    pg = await current_pg()

    if dedupe_key:
        document["dedupe_key"] = dedupe_key

        try:
            # savepoint: a duplicate key must not abort the request's unit of work
            async with pg.begin_nested():
                stored = await q.insert(pg, E, document)
        except IntegrityError:
            return None
    else:
        stored = await q.insert(pg, E, document)

    document["_id"] = stored["_id"]

    await update_doc(
        R.c.number == record["number"],
        set_={"escalated": True},
    )


    label = TYPE_LABELS.get(escalation_type, "Escalation")

    target_text = (
        escalated_to_user_name
        or escalated_to_team
        or "support management"
    )

    await write_audit_event(
        entity_type=record.get("record_type", "incident"),
        entity_id=record["number"],
        action="incident.escalated",
        actor_id=escalated_by,
        changes={"escalated": {"old": record.get("escalated", False), "new": True}},
        metadata={
            "body": f"{label} (L{level}) to {target_text}: {reason}",
            "visibility": "internal",
            "escalation_type": escalation_type,
            "escalation_id": str(stored["_id"]),
            "author_name": escalated_by_name or "System",
        },
    )

    targets = set(notify_user_ids or [])

    if escalated_to_user:
        targets.add(escalated_to_user)

    for user_id in targets:
        if user_id == escalated_by:
            continue

        await queue_notification(
            event_type="escalation.created",
            severity="high",
            title=f"{record['number']} escalated",
            message=(
                f"{label} (level {level}) on {record['number']} "
                f"({record.get('short_description', '')}): {reason}"
            ),
            source_type=record.get("record_type", "incident"),
            source_id=record["number"],
            channel="internal",
            target_type="user",
            target_key=user_id,
            dedupe_key=(
                f"escalation:{stored['_id']}:{user_id}"
            ),
        )

    return serialize(document)


async def list_escalations(
    *,
    record_number: str | None = None,
    status: str | None = None,
    escalation_type: str | None = None,
    assigned_to_user: str | None = None,
    team: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[dict[str, Any]], int]:
    conditions = []

    if record_number:
        conditions.append(E.c.record_number == record_number)

    if status == "open":
        conditions.append(E.c.status.in_(OPEN_STATUSES))
    elif status:
        conditions.append(E.c.status == status)

    if escalation_type:
        conditions.append(E.c.type == escalation_type)

    if assigned_to_user:
        conditions.append(E.c.escalated_to_user == assigned_to_user)

    if team:
        conditions.append(E.c.escalated_to_team == team)

    pg = await current_pg()

    total = await q.count(pg, E, *conditions)

    documents = await q.find(
        pg,
        E,
        *conditions,
        order_by=E.c.created_at.desc(),
        offset=skip,
        limit=limit,
    )

    return [serialize(document) for document in documents], total


async def _transition(
    escalation_id: str,
    *,
    from_statuses: list[str],
    updates: dict[str, Any],
) -> dict[str, Any] | None:
    if not is_object_id(escalation_id):
        return None

    return await q.update_one(
        await current_pg(),
        E,
        E.c.id == str(escalation_id),
        E.c.status.in_(from_statuses),
        set_=updates,
    )


async def acknowledge_escalation(
    escalation_id: str,
    *,
    actor: Any,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = _now(now)

    updated = await _transition(
        escalation_id,
        from_statuses=["open"],
        updates={
            "status": "acknowledged",
            "acknowledged_by": actor.id,
            "acknowledged_by_name": actor.display_name,
            "acknowledged_at": now,
            "updated_at": now,
        },
    )

    if updated is None:
        raise KeyError("Escalation not found or not open")

    await write_audit_event(
        entity_type=updated.get("record_type", "incident"),
        entity_id=updated["record_number"],
        action="escalation.acknowledged",
        actor_id=actor.id,
        metadata={
            "body": (
                f"{TYPE_LABELS.get(updated['type'], 'Escalation')} "
                f"acknowledged by {actor.display_name}."
            ),
            "visibility": "internal",
            "escalation_id": escalation_id,
            "author_name": actor.display_name,
        },
    )

    if updated.get("escalated_by") not in (None, "system", actor.id):
        await queue_notification(
            event_type="escalation.acknowledged",
            severity=None,
            title=f"Escalation acknowledged on {updated['record_number']}",
            message=(
                f"{actor.display_name} acknowledged the "
                f"{updated['type']} escalation."
            ),
            source_type=updated.get("record_type", "incident"),
            source_id=updated["record_number"],
            channel="internal",
            target_type="user",
            target_key=updated["escalated_by"],
        )

    return serialize(updated)


async def resolve_escalation(
    escalation_id: str,
    *,
    actor: Any,
    resolution: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = _now(now)

    updated = await _transition(
        escalation_id,
        from_statuses=OPEN_STATUSES,
        updates={
            "status": "resolved",
            "resolved_by": actor.id,
            "resolved_by_name": actor.display_name,
            "resolved_at": now,
            "resolution": resolution,
            "updated_at": now,
        },
    )

    if updated is None:
        raise KeyError("Escalation not found or already closed")

    await _sync_escalated_flag(updated["record_number"])

    await write_audit_event(
        entity_type=updated.get("record_type", "incident"),
        entity_id=updated["record_number"],
        action="escalation.resolved",
        actor_id=actor.id,
        metadata={
            "body": (
                f"{TYPE_LABELS.get(updated['type'], 'Escalation')} "
                f"resolved: {resolution}"
            ),
            "visibility": "internal",
            "escalation_id": escalation_id,
            "author_name": actor.display_name,
        },
    )

    if updated.get("escalated_by") not in (None, "system", actor.id):
        await queue_notification(
            event_type="escalation.resolved",
            severity=None,
            title=f"Escalation resolved on {updated['record_number']}",
            message=resolution[:300],
            source_type=updated.get("record_type", "incident"),
            source_id=updated["record_number"],
            channel="internal",
            target_type="user",
            target_key=updated["escalated_by"],
        )

    return serialize(updated)
