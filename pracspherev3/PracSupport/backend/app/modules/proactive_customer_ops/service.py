from datetime import UTC, datetime, timedelta

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.sla import nullable_set, sla_breach_predictions
from app.modules.devops.service import serialize
from app.db.tables.notifications import notification_outbox
from app.db.tables.records import records as R
from app.platform.records.repository import find_docs, ne, nin, update_doc
from app.db.compat import dict_conds
from app.db.tables.proactive_customer_ops import nps_campaigns, proactive_customer_notifications, survey_automation_rules, survey_definitions, survey_invitations


def _as_utc(
    value,
):
    if value is None:
        return None

    if isinstance(
        value,
        datetime,
    ):
        if value.tzinfo is None:
            return value.replace(
                tzinfo=UTC
            )

        return value.astimezone(
            UTC
        )

    try:
        parsed = datetime.fromisoformat(
            str(
                value
            ).replace(
                "Z",
                "+00:00",
            )
        )
    except ValueError:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(
            tzinfo=UTC
        )

    return parsed.astimezone(
        UTC
    )


async def create_survey_rule(
    payload,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, survey_automation_rules, match={
            "key":
                payload.key.upper(),
        }, set_={
                "trigger_event":
                    payload.trigger_event,
                "survey_key":
                    payload.survey_key.upper(),
                "delay_minutes":
                    payload.delay_minutes,
                "recipient_field":
                    payload.recipient_field,
                "active":
                    payload.active,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            }, set_on_insert={
                "key":
                    payload.key.upper(),
                "created_by":
                    actor_id,
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, survey_automation_rules, survey_automation_rules.c.key == payload.key.upper())
    ) or {}


async def create_nps_campaign(
    payload,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, nps_campaigns, match={
            "key":
                payload.key.upper(),
        }, set_={
                "name":
                    payload.name,
                "survey_key":
                    payload.survey_key.upper(),
                "customer_organization_ids":
                    payload.customer_organization_ids,
                "active":
                    payload.active,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            }, set_on_insert={
                "key":
                    payload.key.upper(),
                "created_by":
                    actor_id,
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, nps_campaigns, nps_campaigns.c.key == payload.key.upper())
    ) or {}


async def predict_sla_breaches():
    pg = await current_pg()
    now = datetime.now(UTC)

    records = await find_docs(
        R.c.record_type == "incident",
        nin(R.c.state, ["resolved", "closed", "cancelled"]),
        limit=10000,
    )


    predictions = []

    for record in records:
        created_at = _as_utc(
            record.get(
                "created_at"
            )
        )

        if created_at is None:
            continue

        priority = str(
            record.get(
                "priority",
                "P4",
            )
        ).upper()

        base_minutes = {
            "P1":
                240,
            "P2":
                480,
            "P3":
                1440,
            "P4":
                2880,
        }.get(
            priority,
            2880,
        )

        multiplier = float(
            record.get(
                "sla_resolution_multiplier",
                1.0,
            )
        )

        target = (
            created_at
            +
            timedelta(
                minutes=
                    base_minutes
                    *
                    multiplier
            )
        )

        remaining = int(
            (
                target
                -
                now
            ).total_seconds()
        )

        total = max(
            1,
            int(
                (
                    target
                    -
                    created_at
                ).total_seconds()
            ),
        )

        consumed_ratio = (
            1.0
            -
            (
                remaining
                /
                total
            )
        )

        if remaining <= 0:
            risk = "breached"
        elif consumed_ratio >= 0.9:
            risk = "critical"
        elif consumed_ratio >= 0.75:
            risk = "high"
        elif consumed_ratio >= 0.5:
            risk = "medium"
        else:
            risk = "low"

        prediction = {
            "record_type":
                "incident",
            "record_identifier":
                record.get(
                    "number"
                )
                or
                str(
                    record[
                        "_id"
                    ]
                ),
            "priority":
                priority,
            "target_at":
                target,
            "seconds_remaining":
                remaining,
            "consumed_ratio":
                consumed_ratio,
            "risk":
                risk,
            "customer_organization_id":
                record.get(
                    "customer_organization_id"
                ),
            "caller_email":
                record.get(
                    "caller_email"
                ),
            "evaluated_at":
                now,
        }

        await q.upsert(
            await current_pg(),
            sla_breach_predictions,
            match={
                "record_type":
                    "incident",
                "record_identifier":
                    prediction[
                        "record_identifier"
                    ],
            },
            **nullable_set(sla_breach_predictions, {
                **prediction,
                "updated_at":
                    now,
            }),
            set_on_insert={
                "created_at":
                    now,
            },
        )

        predictions.append(
            prediction
        )

        if risk in {
            "critical",
            "breached",
        }:
            existing = await q.get(pg, proactive_customer_notifications, *dict_conds(proactive_customer_notifications, {
                    "record_identifier":
                        prediction[
                            "record_identifier"
                        ],
                    "risk":
                        risk,
                    "state": {
                        "$in": [
                            "queued",
                            "sent",
                        ]
                    },
                }))

            if (
                existing is None
                and
                prediction.get(
                    "caller_email"
                )
            ):
                await q.insert(pg, proactive_customer_notifications, {
                        "record_type":
                            "incident",
                        "record_identifier":
                            prediction[
                                "record_identifier"
                            ],
                        "risk":
                            risk,
                        "recipient":
                            prediction[
                                "caller_email"
                            ],
                        "state":
                            "queued",
                        "created_at":
                            now,
                        "updated_at":
                            now,
                    })

                await q.insert(await current_pg(), notification_outbox,
                    {
                        "event_type":
                            "sla.proactive_update",
                        "recipient":
                            prediction[
                                "caller_email"
                            ],
                        "channel":
                            "email",
                        "subject":
                            (
                                "Service update for "
                                +
                                prediction[
                                    "record_identifier"
                                ]
                            ),
                        "message":
                            (
                                "We are actively working on "
                                +
                                prediction[
                                    "record_identifier"
                                ]
                                +
                                ". Current SLA risk: "
                                +
                                risk
                                +
                                "."
                            ),
                        "payload":
                            prediction,
                        "state":
                            "queued",
                        "attempts":
                            0,
                        "next_attempt_at":
                            now,
                        "created_by":
                            "proactive-sla-worker",
                        "created_at":
                            now,
                        "updated_at":
                            now,
                    }
                )

    return predictions


async def process_survey_automation():
    pg = await current_pg()
    now = datetime.now(UTC)

    rules = await q.find(pg, survey_automation_rules, survey_automation_rules.c.active == True, limit=1000)

    created = 0

    for rule in rules:
        if rule.get(
            "trigger_event"
        ) != "incident.resolved":
            continue

        resolved_records = await find_docs(
            R.c.record_type == "incident",
            R.c.state.in_(["resolved", "closed"]),
            ne(R.c.survey_automation_processed, True),
            limit=1000,
        )


        for record in resolved_records:
            recipient = record.get(
                rule.get(
                    "recipient_field",
                    "caller_email",
                )
            )

            await update_doc(
                R.c.id == record["_id"],
                set_={
                    "survey_automation_processed":
                        True,
                    "survey_automation_processed_at":
                        now,
                },
            )


            if not recipient:
                continue

            survey = await q.get(pg, survey_definitions, survey_definitions.c.key == rule[
                            "survey_key"
                        ], survey_definitions.c.active == True)

            if survey is None:
                continue

            import hashlib
            import secrets

            plain = (
                "pss_"
                +
                secrets.token_urlsafe(
                    42
                )
            )

            await q.insert(pg, survey_invitations, {
                    "survey_key":
                        survey[
                            "key"
                        ],
                    "recipient_email":
                        str(
                            recipient
                        ),
                    "related_type":
                        "incident",
                    "related_identifier":
                        record.get(
                            "number"
                        )
                        or
                        str(
                            record[
                                "_id"
                            ]
                        ),
                    "token_hash":
                        hashlib.sha256(
                            plain.encode(
                                "utf-8"
                            )
                        ).hexdigest(),
                    "state":
                        "pending",
                    "expires_at":
                        now
                        +
                        timedelta(
                            days=30
                        ),
                    "created_by":
                        "survey-automation",
                    "created_at":
                        now,
                    "updated_at":
                        now,
                })

            await q.insert(await current_pg(), notification_outbox,
                {
                    "event_type":
                        "survey.invitation",
                    "recipient":
                        str(
                            recipient
                        ),
                    "channel":
                        "email",
                    "subject":
                        "Please rate your support experience",
                    "message":
                        (
                            "Survey token: "
                            +
                            plain
                        ),
                    "payload": {
                        "survey_key":
                            survey[
                                "key"
                            ],
                        "survey_token":
                            plain,
                    },
                    "state":
                        "queued",
                    "attempts":
                        0,
                    "next_attempt_at":
                        now
                        +
                        timedelta(
                            minutes=
                                int(
                                    rule.get(
                                        "delay_minutes",
                                        0,
                                    )
                                )
                        ),
                    "created_by":
                        "survey-automation",
                    "created_at":
                        now,
                    "updated_at":
                        now,
                }
            )

            created += 1

    return {
        "survey_invitations_created":
            created
    }


