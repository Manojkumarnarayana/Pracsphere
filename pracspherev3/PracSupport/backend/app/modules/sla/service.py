from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.ai_advanced import platform_events
from app.db.tables.requests import service_requests
from app.db.tables.sla import nullable_set, sla_calendars, sla_instances
from app.modules.sla.schema import (
    SlaCalendarCreate,
)
from app.platform.events.schema import PlatformEvent
from app.platform.events.service import event_bus
from app.db.tables.records import records as R
from app.platform.records.repository import update_doc


def serialize(
    document: dict[str, Any] | None,
):
    if document is None:
        return None

    result = dict(
        document
    )

    object_id = result.pop(
        "_id",
        None,
    )

    if object_id is not None:
        result["id"] = str(
            object_id
        )

    return result


def _time_value(
    value: Any,
) -> time:
    if isinstance(
        value,
        time,
    ):
        return value

    return time.fromisoformat(
        str(
            value
        )
    )


async def add_business_minutes(
    *,
    start: datetime,
    minutes: int,
    calendar_key: str,
) -> datetime:
    calendar = await q.get(
        await current_pg(),
        sla_calendars,
        sla_calendars.c.key == calendar_key,
        sla_calendars.c.active.is_(True),
    )

    if (
        calendar is None
        or
        calendar.get(
            "mode"
        )
        ==
        "24x7"
    ):
        return (
            start
            +
            timedelta(
                minutes=
                    minutes
            )
        )

    timezone = ZoneInfo(
        calendar.get(
            "timezone",
            "Asia/Kolkata",
        )
    )

    current = start.astimezone(
        timezone
    )

    remaining_seconds = max(
        0,
        int(
            minutes
            *
            60
        ),
    )

    windows = calendar.get(
        "business_windows",
        [],
    )

    safety_days = 0

    while (
        remaining_seconds
        >
        0
    ):
        safety_days += 1

        if safety_days > 370:
            raise RuntimeError(
                "SLA calendar has no usable business window"
            )

        day_windows = sorted(
            [
                window
                for window
                in windows
                if int(
                    window[
                        "day"
                    ]
                )
                ==
                current.weekday()
            ],
            key=
                lambda window:
                    str(
                        window[
                            "start"
                        ]
                    ),
        )

        consumed_today = False

        for window in day_windows:
            start_time = _time_value(
                window[
                    "start"
                ]
            )

            end_time = _time_value(
                window[
                    "end"
                ]
            )

            window_start = datetime.combine(
                current.date(),
                start_time,
                tzinfo=
                    timezone,
            )

            window_end = datetime.combine(
                current.date(),
                end_time,
                tzinfo=
                    timezone,
            )

            if current < window_start:
                current = window_start

            if current >= window_end:
                continue

            available_seconds = int(
                (
                    window_end
                    -
                    current
                ).total_seconds()
            )

            if (
                remaining_seconds
                <=
                available_seconds
            ):
                current = (
                    current
                    +
                    timedelta(
                        seconds=
                            remaining_seconds
                    )
                )

                remaining_seconds = 0
                break

            remaining_seconds -= (
                available_seconds
            )

            current = window_end
            consumed_today = True

        if remaining_seconds > 0:
            next_date = (
                current.date()
                +
                timedelta(
                    days=1
                )
            )

            current = datetime.combine(
                next_date,
                time(
                    0,
                    0,
                ),
                tzinfo=
                    timezone,
            )

            if not day_windows:
                consumed_today = True

        if (
            remaining_seconds > 0
            and
            not consumed_today
            and
            not day_windows
        ):
            continue

    return current.astimezone(
        UTC
    )


async def _persist_event(
    *,
    event_type: str,
    entity_type: str,
    entity_id: str,
    actor_id: str,
    payload: dict[str, Any],
):
    pg = await current_pg()
    await q.insert(pg, platform_events, 
        {
            "event_type":
                event_type,
            "source_module":
                "sla",
            "entity_type":
                entity_type,
            "entity_id":
                entity_id,
            "actor_id":
                actor_id,
            "payload":
                payload,
            "occurred_at":
                datetime.now(UTC),
        }
    )


async def list_calendars():
    pg = await current_pg()

    total = await q.count(
        pg,
        sla_calendars,
    )

    documents = await q.find(
        pg,
        sla_calendars,
        order_by=sla_calendars.c.name.asc(),
        limit=500,
    )

    return (
        [
            serialize(
                document
            ) or {}
            for document
            in documents
        ],
        total,
    )


async def create_calendar(
    payload: SlaCalendarCreate,
):
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(
            mode="json"
        ),
        "created_at":
            now,
        "updated_at":
            now,
    }

    return serialize(
        await q.upsert(
            await current_pg(),
            sla_calendars,
            match={
                "key":
                    payload.key
            },
            **nullable_set(sla_calendars, document),
        )
    ) or {}


async def apply_pause_condition(
    *,
    record_number: str,
    state: str,
    actor_id: str,
):
    """
    Pause/resume active SLA instances based on the calendar's
    configured pause states.

    Batch 07 stores accumulated paused seconds so later batches
    can calculate true business-time deadlines.
    """

    pg = await current_pg()

    instances = await q.find(
        pg,
        sla_instances,
        sla_instances.c.record_number == record_number,
        sla_instances.c.status.in_(
            [
                "running",
                "paused",
            ]
        ),
        limit=100,
    )

    now = datetime.now(
        UTC
    )

    paused = 0
    resumed = 0

    for instance in instances:
        calendar_key = instance.get(
            "calendar_key",
            "standard-business-hours",
        )

        calendar = await q.get(
            pg,
            sla_calendars,
            sla_calendars.c.key == calendar_key,
            sla_calendars.c.active.is_(True),
        )

        pause_states = (
            calendar.get(
                "pause_states",
                [],
            )
            if calendar
            else [
                "pending_customer",
                "on_hold",
            ]
        )

        should_pause = state in pause_states

        if (
            should_pause
            and
            instance.get(
                "status"
            )
            ==
            "running"
        ):
            await q.update_one(
                pg,
                sla_instances,
                sla_instances.c.id == instance["_id"],
                **nullable_set(sla_instances, {
                    "status":
                        "paused",
                    "paused_at":
                        now,
                    "pause_state":
                        state,
                }),
            )

            paused += 1

            await _persist_event(
                event_type="sla.paused",
                entity_type=
                    instance.get(
                        "record_type",
                        "record",
                    ),
                entity_id=
                    record_number,
                actor_id=
                    actor_id,
                payload={
                    "state":
                        state,
                    "policy_key":
                        instance.get(
                            "policy_key"
                        ),
                },
            )

            await event_bus.publish(
                PlatformEvent(
                    event_type="sla.paused",
                    source_module="sla",
                    entity_type=
                        instance.get(
                            "record_type",
                            "record",
                        ),
                    entity_id=
                        record_number,
                    actor_id=
                        actor_id,
                    payload={
                        "state":
                            state,
                        "policy_key":
                            instance.get(
                                "policy_key"
                            ),
                    },
                )
            )

        elif (
            not should_pause
            and
            instance.get(
                "status"
            )
            ==
            "paused"
        ):
            paused_at = instance.get(
                "paused_at"
            )

            previous_seconds = int(
                instance.get(
                    "paused_seconds",
                    0,
                )
            )

            additional_seconds = 0

            if paused_at:
                if paused_at.tzinfo is None:
                    paused_at = paused_at.replace(
                        tzinfo=UTC
                    )

                additional_seconds = max(
                    0,
                    int(
                        (
                            now
                            -
                            paused_at
                        ).total_seconds()
                    ),
                )

            resolution_due_at = instance.get(
                "resolution_due_at"
            )

            response_due_at = instance.get(
                "response_due_at"
            )

            if resolution_due_at:
                resolution_due_at = (
                    resolution_due_at
                    +
                    timedelta(
                        seconds=
                            additional_seconds
                    )
                )

            if response_due_at:
                response_due_at = (
                    response_due_at
                    +
                    timedelta(
                        seconds=
                            additional_seconds
                    )
                )

            await q.update_one(
                pg,
                sla_instances,
                sla_instances.c.id == instance["_id"],
                **nullable_set(sla_instances, {
                    "status":
                        "running",
                    "paused_at":
                        None,
                    "pause_state":
                        None,
                    "paused_seconds":
                        (
                            previous_seconds
                            +
                            additional_seconds
                        ),
                    "resolution_due_at":
                        resolution_due_at,
                    "response_due_at":
                        response_due_at,
                }),
            )

            await update_doc(
                R.c.number == record_number,
                set_={
                    "sla_resolution_due_at":
                        resolution_due_at,
                    "sla_response_due_at":
                        response_due_at,
                },
            )

            await q.update_one(
                await current_pg(),
                service_requests,
                service_requests.c.number == record_number,
                set_={
                    "sla_resolution_due_at":
                        resolution_due_at,
                },
            )

            resumed += 1

            await _persist_event(
                event_type="sla.resumed",
                entity_type=
                    instance.get(
                        "record_type",
                        "record",
                    ),
                entity_id=
                    record_number,
                actor_id=
                    actor_id,
                payload={
                    "state":
                        state,
                    "policy_key":
                        instance.get(
                            "policy_key"
                        ),
                },
            )

            await event_bus.publish(
                PlatformEvent(
                    event_type="sla.resumed",
                    source_module="sla",
                    entity_type=
                        instance.get(
                            "record_type",
                            "record",
                        ),
                    entity_id=
                        record_number,
                    actor_id=
                        actor_id,
                    payload={
                        "state":
                            state,
                        "policy_key":
                            instance.get(
                                "policy_key"
                            ),
                    },
                )
            )

    return (
        paused,
        resumed,
    )


async def evaluate_breaches(
    *,
    actor_id: str = "system",
):
    now = datetime.now(
        UTC
    )

    pg = await current_pg()

    instances = await q.find(
        pg,
        sla_instances,
        sla_instances.c.status == "running",
        sla_instances.c.resolution_due_at <= now,
        limit=10000,
    )

    breached = 0

    for instance in instances:
        updated = await q.update_one(
            pg,
            sla_instances,
            sla_instances.c.id == instance["_id"],
            sla_instances.c.status == "running",
            **nullable_set(sla_instances, {
                "status":
                    "breached",
                "breached_at":
                    now,
            }),
        )

        if updated is None:
            continue

        breached += 1

        record_number = updated.get(
            "record_number"
        )

        if record_number:
            await update_doc(
                R.c.number == record_number,
                set_={
                    "sla_status":
                        "breached"
                },
            )

            await q.update_one(
                await current_pg(),
                service_requests,
                service_requests.c.number == record_number,
                set_={
                    "sla_status":
                        "breached"
                },
            )

        breach_payload = {
            "policy_key":
                updated.get(
                    "policy_key"
                ),
            "resolution_due_at":
                (
                    updated.get(
                        "resolution_due_at"
                    ).isoformat()
                    if updated.get(
                        "resolution_due_at"
                    )
                    else None
                ),
        }

        await _persist_event(
            event_type="sla.breached",
            entity_type=
                updated.get(
                    "record_type",
                    "record",
                ),
            entity_id=
                record_number
                or
                updated.get(
                    "record_id",
                    "",
                ),
            actor_id=
                actor_id,
            payload=
                breach_payload,
        )

        await event_bus.publish(
            PlatformEvent(
                event_type="sla.breached",
                source_module="sla",
                entity_type=
                    updated.get(
                        "record_type",
                        "record",
                    ),
                entity_id=
                    record_number
                    or
                    updated.get(
                        "record_id",
                        "",
                    ),
                actor_id=
                    actor_id,
                payload=breach_payload,
            )
        )

    # one grouped count instead of two count_documents calls
    counts = await status_counts(pg)

    total_running = sum(
        counts.get(status, 0)
        for status in (
            "running",
            "paused",
            "breached",
        )
    )

    paused_count = counts.get(
        "paused",
        0,
    )

    return {
        "evaluated":
            total_running,
        "breached":
            breached,
        "paused":
            paused_count,
        "resumed":
            0,
    }


async def status_counts(
    pg: Any,
) -> dict[str, int]:
    """Legacy (Batch-07) instances per status, for the current tenant."""

    from sqlalchemy import func, select

    from app.db.tenancy import where

    rows = await pg.execute(
        select(
            sla_instances.c.status,
            func.count(),
        )
        .where(
            where(
                sla_instances,
                sla_instances.c.status.is_not(None),
            )
        )
        .group_by(
            sla_instances.c.status
        )
    )

    return {
        status: int(total)
        for status, total in rows.all()
    }
