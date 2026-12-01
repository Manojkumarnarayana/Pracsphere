from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.sla import escalation_policies
from app.db.tables.support_ops import oncall_rotations, oncall_schedules
from app.modules.devops.service import serialize
from app.modules.oncall.schema import (
    EscalationPolicyCreate,
    OnCallRotationCreate,
    OnCallScheduleCreate,
)


async def create_schedule(
    payload: OnCallScheduleCreate,
    *,
    actor_id: str,
):
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    pg = await current_pg()

    try:
        # savepoint: a duplicate key must not abort the request's unit of work
        async with pg.begin_nested():
            stored = await q.insert(
                pg,
                oncall_schedules,
                document,
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="On-call schedule key already exists",
        ) from exc

    return serialize(stored) or {}


async def list_schedules():
    documents = await q.find(
        await current_pg(),
        oncall_schedules,
        order_by=oncall_schedules.c.name.asc(),
        limit=5000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def create_rotation(
    payload: OnCallRotationCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()

    schedule = await q.get(
        pg,
        oncall_schedules,
        oncall_schedules.c.key == payload.schedule_key.upper(),
    )

    if schedule is None:
        raise HTTPException(
            status_code=404,
            detail="On-call schedule not found",
        )

    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "schedule_key":
            payload.schedule_key.upper(),
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    stored = await q.insert(
        pg,
        oncall_rotations,
        document,
    )

    return serialize(stored) or {}


async def list_rotations(
    *,
    schedule_key: str | None = None,
):
    conditions = []

    if schedule_key:
        conditions.append(
            oncall_rotations.c.schedule_key == schedule_key.upper()
        )

    documents = await q.find(
        await current_pg(),
        oncall_rotations,
        *conditions,
        order_by=oncall_rotations.c.starts_at.asc(),
        limit=5000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def current_oncall(
    *,
    schedule_key: str,
    at: datetime | None = None,
):
    at = at or datetime.now(
        UTC
    )

    rotation = await q.get(
        await current_pg(),
        oncall_rotations,
        oncall_rotations.c.schedule_key == schedule_key.upper(),
        oncall_rotations.c.active.is_(True),
        oncall_rotations.c.starts_at <= at,
        order_by=oncall_rotations.c.starts_at.desc(),
    )

    if rotation is None:
        return {
            "schedule_key":
                schedule_key.upper(),
            "user_id":
                None,
            "rotation_name":
                None,
            "shift_start":
                None,
            "shift_end":
                None,
        }

    users = rotation.get(
        "user_ids",
        [],
    )

    if not users:
        return {
            "schedule_key":
                schedule_key.upper(),
            "user_id":
                None,
            "rotation_name":
                rotation.get(
                    "name"
                ),
            "shift_start":
                None,
            "shift_end":
                None,
        }

    shift_hours = max(
        1,
        int(
            rotation.get(
                "shift_hours",
                24,
            )
        ),
    )

    # PostgreSQL hands timestamps back as naive UTC
    starts_at = rotation["starts_at"].replace(tzinfo=UTC)

    if at.tzinfo is None:
        at = at.replace(tzinfo=UTC)

    elapsed_hours = max(
        0.0,
        (
            at
            -
            starts_at
        ).total_seconds()
        /
        3600.0,
    )

    shift_number = int(
        elapsed_hours
        //
        shift_hours
    )

    user_id = users[
        shift_number
        %
        len(
            users
        )
    ]

    shift_start = (
        starts_at
        +
        timedelta(
            hours=
                shift_number
                *
                shift_hours
        )
    )

    shift_end = shift_start + timedelta(
        hours=
            shift_hours
    )

    return {
        "schedule_key":
            schedule_key.upper(),
        "user_id":
            user_id,
        "rotation_name":
            rotation.get(
                "name"
            ),
        "shift_start":
            shift_start,
        "shift_end":
            shift_end,
    }


async def create_escalation_policy(
    payload: EscalationPolicyCreate,
    *,
    actor_id: str,
):
    now = datetime.now(
        UTC
    )

    document = {
        **payload.model_dump(),
        "created_by":
            actor_id,
        "created_at":
            now,
        "updated_at":
            now,
    }

    pg = await current_pg()

    try:
        # savepoint: a duplicate key must not abort the request's unit of work
        async with pg.begin_nested():
            stored = await q.insert(
                pg,
                escalation_policies,
                document,
            )
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Escalation policy key already exists",
        ) from exc

    return serialize(
        stored
    ) or {}


async def list_escalation_policies():
    documents = await q.find(
        await current_pg(),
        escalation_policies,
        order_by=escalation_policies.c.name.asc(),
        limit=5000,
    )

    return (
        [
            serialize(document) or {}
            for document in documents
        ],
        len(
            documents
        ),
    )


async def matching_escalation_policy(
    *,
    severity: str | None,
    rule_key: str | None,
):
    policies = await q.find(
        await current_pg(),
        escalation_policies,
        escalation_policies.c.active.is_(True),
        order_by=escalation_policies.c.created_at.asc(),
        limit=5000,
    )

    for policy in policies:
        severities = policy.get(
            "severities",
            [],
        )

        rule_keys = policy.get(
            "alert_rule_keys",
            [],
        )

        severity_matches = (
            not severities
            or
            severity in severities
        )

        rule_matches = (
            not rule_keys
            or
            rule_key in rule_keys
        )

        if (
            severity_matches
            and
            rule_matches
        ):
            return policy

    return None
