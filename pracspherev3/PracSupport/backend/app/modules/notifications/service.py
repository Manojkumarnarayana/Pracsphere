from datetime import UTC, datetime, timedelta

import httpx
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.alerts import alert_instances
from app.db.tables.notifications import notification_policies, notifications
from app.modules.devops.service import serialize
from app.modules.notifications.schema import NotificationPolicyCreate
from app.modules.oncall.service import (
    current_oncall,
    matching_escalation_policy,
)


async def create_notification_policy(
    payload: NotificationPolicyCreate,
    *,
    actor_id: str,
):
    if payload.channel == "webhook" and not payload.webhook_url:
        raise HTTPException(
            status_code=400,
            detail="webhook_url is required for webhook policies",
        )

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    pg = await current_pg()
    try:
        async with pg.begin_nested():
            row = await q.insert(pg, notification_policies, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Notification policy key already exists",
        ) from exc

    return serialize(row) or {}


async def list_notification_policies():
    documents = await q.find(
        await current_pg(),
        notification_policies,
        order_by=notification_policies.c.name.asc(),
        limit=5000,
    )

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def list_notifications(
    *,
    user_id: str | None = None,
):
    conds = []

    if user_id:
        conds.append(notifications.c.resolved_user_id == user_id)

    documents = await q.find(
        await current_pg(),
        notifications,
        *conds,
        order_by=notifications.c.created_at.desc(),
        limit=10000,
    )

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def mark_notification_read(
    *,
    notification_id: str,
    user_id: str,
):
    # Only the resolved recipient can mark a notification read.
    result = await q.update_one(
        await current_pg(),
        notifications,
        notifications.c.id == str(notification_id),
        notifications.c.resolved_user_id == user_id,
        set_={"read_at": datetime.now(UTC)},
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Notification not found",
        )

    return serialize(result) or {}


async def mark_all_notifications_read(
    *,
    user_id: str,
) -> int:
    rows = await q.update(
        await current_pg(),
        notifications,
        notifications.c.resolved_user_id == user_id,
        notifications.c.read_at.is_(None),
        set_={"read_at": datetime.now(UTC)},
    )

    return len(rows)


async def resolve_target(
    *,
    target_type: str,
    target_key: str,
):
    if target_type == "user":
        return target_key

    if target_type == "oncall_schedule":
        current = await current_oncall(
            schedule_key=
                target_key,
        )

        return current.get(
            "user_id"
        )

    if target_type == "group":
        from sqlalchemy import or_

        from app.db import query as q
        from app.db.engine import current_pg
        from app.db.tables.identity import groups

        group = await q.get(
            await current_pg(),
            groups,
            or_(
                groups.c.key == target_key,
                groups.c.name == target_key,
            ),
        )

        if not group:
            return None

        members = group.get(
            "member_user_ids",
            [],
        )

        return (
            members[
                0
            ]
            if members
            else None
        )

    return None


async def queue_notification(
    *,
    event_type: str,
    severity: str | None,
    title: str,
    message: str,
    source_type: str,
    source_id: str,
    channel: str,
    target_type: str,
    target_key: str,
    webhook_url: str | None = None,
    dedupe_key: str | None = None,
):
    pg = await current_pg()

    if dedupe_key:
        existing = await q.get(pg, notifications, notifications.c.dedupe_key == dedupe_key)

        if existing:
            return serialize(
                existing
            ) or {}

    resolved_user_id = await resolve_target(
        target_type=
            target_type,
        target_key=
            target_key,
    )

    now = datetime.now(
        UTC
    )

    document = {
        "event_type":
            event_type,
        "severity":
            severity,
        "channel":
            channel,
        "target_type":
            target_type,
        "target_key":
            target_key,
        "resolved_user_id":
            resolved_user_id,
        "webhook_url":
            webhook_url,
        "title":
            title,
        "message":
            message,
        "state":
            "queued",
        "source_type":
            source_type,
        "source_id":
            source_id,
        "attempt_count":
            0,
        "last_error":
            None,
        "created_at":
            now,
        "delivered_at":
            None,
    }

    if dedupe_key:
        document[
            "dedupe_key"
        ] = dedupe_key

    try:
        async with pg.begin_nested():
            row = await q.insert(pg, notifications, document)
    except IntegrityError:
        # a concurrent request queued the same dedupe key first
        row = await q.get(pg, notifications, notifications.c.dedupe_key == dedupe_key)

    return serialize(row) or {}


async def queue_policy_notifications(
    *,
    event_type: str,
    severity: str | None,
    title: str,
    message: str,
    source_type: str,
    source_id: str,
):
    policies = await q.find(
        await current_pg(),
        notification_policies,
        notification_policies.c.active.is_(True),
        limit=5000,
    )

    queued = []

    for policy in policies:
        event_types = policy.get(
            "event_types",
            [],
        )

        severities = policy.get(
            "severities",
            [],
        )

        if (
            event_types
            and
            event_type not in event_types
        ):
            continue

        if (
            severities
            and
            severity not in severities
        ):
            continue

        notification = await queue_notification(
            event_type=
                event_type,
            severity=
                severity,
            title=
                title,
            message=
                message,
            source_type=
                source_type,
            source_id=
                source_id,
            channel=
                policy.get(
                    "channel",
                    "internal",
                ),
            target_type=
                policy.get(
                    "target_type",
                    "oncall_schedule",
                ),
            target_key=
                policy[
                    "target_key"
                ],
            webhook_url=
                policy.get(
                    "webhook_url"
                ),
            dedupe_key=(
                f"policy:{policy['key']}:"
                f"{source_type}:{source_id}:"
                f"{event_type}"
            ),
        )

        queued.append(
            notification
        )

    return queued


async def process_notification(
    notification: dict,
):
    now = datetime.now(
        UTC
    )

    try:
        if notification.get(
            "channel"
        ) == "webhook":
            url = notification.get(
                "webhook_url"
            )

            if not url:
                raise RuntimeError(
                    "Webhook URL is missing"
                )

            async with httpx.AsyncClient(
                timeout=15.0,
            ) as client:
                response = await client.post(
                    url,
                    json={
                        "event_type":
                            notification[
                                "event_type"
                            ],
                        "severity":
                            notification.get(
                                "severity"
                            ),
                        "title":
                            notification[
                                "title"
                            ],
                        "message":
                            notification[
                                "message"
                            ],
                        "source_type":
                            notification[
                                "source_type"
                            ],
                        "source_id":
                            notification[
                                "source_id"
                            ],
                    },
                )

                response.raise_for_status()

        await q.update_one(
            await current_pg(),
            notifications,
            notifications.c.id == str(notification["_id"]),
            set_={"state": "delivered", "delivered_at": now},
            unset=["last_error"],  # NULL (a None in set_ binds as jsonb on a text column)
            inc={"attempt_count": 1},
        )

        return True

    except Exception as exc:
        await q.update_one(
            await current_pg(),
            notifications,
            notifications.c.id == str(notification["_id"]),
            set_={"state": "failed", "last_error": str(exc)[:2000]},
            inc={"attempt_count": 1},
        )

        return False


async def process_alert_escalations():
    pg = await current_pg()
    now = datetime.now(
        UTC
    )

    alerts = await q.find(pg, alert_instances, alert_instances.c.state == "open", limit=5000)

    emitted = 0

    for alert in alerts:
        policy = await matching_escalation_policy(
            severity=
                alert.get(
                    "severity"
                ),
            rule_key=
                alert.get(
                    "rule_key"
                ),
        )

        if not policy:
            continue

        age_minutes = max(
            0.0,
            (
                now
                -
                alert[
                    "first_triggered_at"
                ]
            ).total_seconds()
            /
            60.0,
        )

        levels = sorted(
            policy.get(
                "levels",
                [],
            ),
            key=lambda item: item[
                "delay_minutes"
            ],
        )

        for index, level in enumerate(
            levels
        ):
            if age_minutes < float(
                level[
                    "delay_minutes"
                ]
            ):
                continue

            dedupe_key = (
                f"escalation:{alert['_id']}:"
                f"{policy['key']}:{index}"
            )

            existing = await q.exists(
                await current_pg(),
                notifications,
                notifications.c.dedupe_key == dedupe_key,
            )

            if existing:
                continue

            await queue_notification(
                event_type=
                    "alert.escalated",
                severity=
                    alert.get(
                        "severity"
                    ),
                title=(
                    f"Alert escalation: "
                    f"{alert.get('rule_key')}"
                ),
                message=(
                    f"Alert {alert.get('rule_key')} "
                    f"has remained open for "
                    f"{int(age_minutes)} minute(s). "
                    f"Observed value "
                    f"{alert.get('observed_value')}."
                ),
                source_type=
                    "alert",
                source_id=
                    str(
                        alert[
                            "_id"
                        ]
                    ),
                channel=
                    "internal",
                target_type=
                    level[
                        "target_type"
                    ],
                target_key=
                    level[
                        "target_key"
                    ],
                dedupe_key=
                    dedupe_key,
            )

            emitted += 1

    return emitted


# Indexes: app/db/tables/notifications.py (PostgreSQL)
