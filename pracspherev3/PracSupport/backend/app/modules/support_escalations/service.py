from datetime import UTC, datetime, timedelta

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.support_escalations import support_escalation_policies
from app.db.tables.case_intelligence import support_cases
from app.db.tables.service_ops_command import support_escalation_events


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    await q.upsert(pg, support_escalation_policies, match={
            "key":
                key
        }, set_={
                **payload.model_dump(),
                "key":
                    key,
                "target_group_key":
                    payload.target_group_key.upper(),
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            }, set_on_insert={
                "created_by":
                    actor_id,
                "created_at":
                    now,
            })

    return serialize(
        await q.get(pg, support_escalation_policies, support_escalation_policies.c.key == key)
    ) or {}


async def process_escalations():
    pg = await current_pg()
    now = datetime.now(UTC)

    policies = await q.find(pg, support_escalation_policies, support_escalation_policies.c.active == True, order_by=support_escalation_policies.c.trigger_after_minutes.asc().nulls_first(), limit=1000)

    escalated = 0

    for policy in policies:
        threshold = now - timedelta(
            minutes=int(
                policy[
                    "trigger_after_minutes"
                ]
            )
        )

        conds = [
            support_cases.c.created_at <= threshold,
            support_cases.c.state.not_in(["resolved", "closed"]),
        ]

        if policy.get("priority"):
            conds.append(q.field(support_cases, "priority").astext == str(policy["priority"]))

        candidates = await q.find(pg, support_cases, *conds, limit=500)

        for case in candidates:
            case_id = str(
                case[
                    "_id"
                ]
            )

            event_key = (
                policy[
                    "key"
                ]
                +
                ":"
                +
                case_id
            )

            existing = await q.get(pg, support_escalation_events, support_escalation_events.c.event_key == event_key)

            if existing:
                continue

            await q.insert(pg, support_escalation_events, {
                    "event_key":
                        event_key,
                    "policy_key":
                        policy[
                            "key"
                        ],
                    "case_id":
                        case_id,
                    "target_group_key":
                        policy[
                            "target_group_key"
                        ],
                    "state":
                        "open",
                    "created_at":
                        now,
                })

            escalated += 1

    return escalated


async def summary():
    pg = await current_pg()
    open_count = await q.count(pg, support_escalation_events, support_escalation_events.c.state == "open")

    recent = await q.find(pg, support_escalation_events, order_by=support_escalation_events.c.created_at.desc().nulls_last(), limit=100)

    return {
        "open":
            open_count,
        "items": [
            serialize(
                row
            )
            or
            {}
            for row in recent
        ],
    }

