from collections import defaultdict
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.cost_to_serve import cost_to_serve_events, cost_to_serve_rates, customer_cost_to_serve_snapshots, voice_runtime_assignments
from app.db.compat import conds
from app.db.tables.agent_assist import omnichannel_conversations


def _parse(value: str):
    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)

    return dt.astimezone(UTC)


async def upsert_rate(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, cost_to_serve_rates, match={"key": payload.key.upper()}, set_={
                **payload.model_dump(),
                "key": payload.key.upper(),
                "channel": payload.channel.lower(),
                "currency": payload.currency.upper(),
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, cost_to_serve_rates, cost_to_serve_rates.c.key == payload.key.upper())
    ) or {}


async def build_events(start: datetime, end: datetime, currency: str):
    pg = await current_pg()
    rates = await q.find(pg, cost_to_serve_rates, cost_to_serve_rates.c.currency == currency, cost_to_serve_rates.c.active == True, limit=1000)

    rate_map = {
        row["channel"]: row
        for row in rates
    }

    created = 0

    conversations = await q.find(pg, omnichannel_conversations, *conds(omnichannel_conversations, {
            "created_at": {
                "$gte": start,
                "$lt": end,
            },
        }), limit=200000)

    for row in conversations:
        channel = str(
            row.get("channel", "chat")
        ).lower()

        rate = rate_map.get(channel)

        if not rate:
            continue

        event_key = (
            "conversation:"
            +
            str(row["_id"])
        )

        if await q.get(pg, cost_to_serve_events, cost_to_serve_events.c.event_key == event_key):
            continue

        started = row.get("created_at")
        ended = row.get("closed_at") or row.get("updated_at") or started
        minutes = max(
            0.0,
            (ended - started).total_seconds() / 60.0
            if started and ended
            else 0.0,
        )

        cost = (
            minutes
            /
            60.0
            *
            float(rate.get("hourly_cost", 0) or 0)
            +
            float(rate.get("fixed_event_cost", 0) or 0)
        )

        await q.insert(pg, cost_to_serve_events, {
                "event_key": event_key,
                "source_type": "conversation",
                "source_id": str(row["_id"]),
                "channel": channel,
                "customer_organization_id": row.get("customer_organization_id"),
                "agent_user_id": row.get("assigned_agent_id"),
                "minutes": minutes,
                "cost": cost,
                "currency": currency,
                "occurred_at": started,
                "created_at": datetime.now(UTC),
            })

        created += 1

    calls = await q.find(pg, voice_runtime_assignments, voice_runtime_assignments.c.created_at >= start, voice_runtime_assignments.c.created_at < end, limit=200000)

    voice_rate = rate_map.get("voice")

    if voice_rate:
        for row in calls:
            event_key = (
                "voice:"
                +
                str(row["_id"])
            )

            if await q.get(pg, cost_to_serve_events, cost_to_serve_events.c.event_key == event_key):
                continue

            started = row.get("connected_at") or row.get("queued_at")
            ended = row.get("ended_at") or row.get("updated_at") or started
            minutes = max(
                0.0,
                (ended - started).total_seconds() / 60.0
                if started and ended
                else 0.0,
            )

            cost = (
                minutes
                /
                60.0
                *
                float(voice_rate.get("hourly_cost", 0) or 0)
                +
                float(voice_rate.get("fixed_event_cost", 0) or 0)
            )

            await q.insert(pg, cost_to_serve_events, {
                    "event_key": event_key,
                    "source_type": "voice",
                    "source_id": str(row["_id"]),
                    "channel": "voice",
                    "customer_organization_id": row.get("customer_organization_id"),
                    "agent_user_id": row.get("agent_user_id"),
                    "minutes": minutes,
                    "cost": cost,
                    "currency": currency,
                    "occurred_at": started,
                    "created_at": datetime.now(UTC),
                })

            created += 1

    return created


async def compute_snapshot(payload, actor_id: str):
    pg = await current_pg()
    start = _parse(payload.period_start)
    end = _parse(payload.period_end)

    if end <= start:
        raise ValueError("Cost-to-serve period end must be after start")

    currency = payload.currency.upper()

    await build_events(
        start,
        end,
        currency,
    )

    rows = await q.find(pg, cost_to_serve_events, cost_to_serve_events.c.currency == currency, cost_to_serve_events.c.occurred_at >= start, cost_to_serve_events.c.occurred_at < end, limit=500000)

    grouped = defaultdict(
        lambda: {
            "total_cost": 0.0,
            "total_minutes": 0.0,
            "events": 0,
            "channels": defaultdict(float),
            "agents": defaultdict(float),
        }
    )

    for row in rows:
        customer_id = str(
            row.get("customer_organization_id") or "UNASSIGNED"
        )

        bucket = grouped[customer_id]
        cost = float(row.get("cost", 0) or 0)
        minutes = float(row.get("minutes", 0) or 0)
        channel = str(row.get("channel", "unknown"))
        agent = str(row.get("agent_user_id") or "UNASSIGNED")

        bucket["total_cost"] += cost
        bucket["total_minutes"] += minutes
        bucket["events"] += 1
        bucket["channels"][channel] += cost
        bucket["agents"][agent] += cost

    now = datetime.now(UTC)
    items = []

    for customer_id, bucket in grouped.items():
        result = await q.insert(pg, customer_cost_to_serve_snapshots, {
                "customer_organization_id": customer_id,
                "period_start": start,
                "period_end": end,
                "currency": currency,
                "total_cost": bucket["total_cost"],
                "total_minutes": bucket["total_minutes"],
                "event_count": bucket["events"],
                "channel_costs": dict(bucket["channels"]),
                "agent_costs": dict(bucket["agents"]),
                "generated_by": actor_id,
                "created_at": now,
            })

        items.append(
            {
                "snapshot_id": str(result["_id"]),
                "customer_organization_id": customer_id,
                "total_cost": bucket["total_cost"],
                "total_minutes": bucket["total_minutes"],
                "event_count": bucket["events"],
                "channel_costs": dict(bucket["channels"]),
            }
        )

    return {
        "items": items,
        "total": len(items),
    }

