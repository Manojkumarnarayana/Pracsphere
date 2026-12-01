from collections import defaultdict
from datetime import UTC, datetime
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, update_args
from app.db.tables.customer_profitability import customer_profitability_snapshots, support_cost_rates
from app.db.tables.records import records
from app.modules.devops.service import serialize
from app.platform.records.repository import find_docs
from app.db.tables.agent_assist import omnichannel_conversations
from app.db.tables.accounting_journals import credit_notes, posted_invoices


def _parse(value: str):
    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        result = result.replace(tzinfo=UTC)

    return result.astimezone(UTC)


async def upsert_rate(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, support_cost_rates, match=match_of({
            "key": payload.key.upper(),
        }), **update_args(support_cost_rates, {
            "$set": {
                **payload.model_dump(),
                "key": payload.key.upper(),
                "activity": payload.activity.upper(),
                "currency": payload.currency.upper(),
                "updated_by": actor_id,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_by": actor_id,
                "created_at": now,
            },
        }))

    return serialize(
        await q.get(pg, support_cost_rates, *conds(support_cost_rates, {"key": payload.key.upper()}))
    ) or {}


async def compute_snapshot(payload, actor_id: str):
    pg = await current_pg()
    start = _parse(payload.period_start)
    end = _parse(payload.period_end)

    if end <= start:
        raise ValueError("Profitability period end must be after start")

    currency = payload.currency.upper()
    now = datetime.now(UTC)

    posted = await q.find(pg, posted_invoices, *conds(posted_invoices, {
            "currency": currency,
            "posted_at": {
                "$gte": start,
                "$lt": end,
            },
        }), limit=100000)

    credits = await q.find(pg, credit_notes, *conds(credit_notes, {
            "currency": currency,
            "created_at": {
                "$gte": start,
                "$lt": end,
            },
        }), limit=100000)

    rates = await q.find(pg, support_cost_rates, *conds(support_cost_rates, {
            "currency": currency,
            "active": True,
        }), limit=1000)

    rate_map = {
        row["activity"]: float(row.get("unit_cost", 0) or 0)
        for row in rates
    }

    values = defaultdict(
        lambda: {
            "revenue": 0.0,
            "credits": 0.0,
            "support_cost": 0.0,
            "incident_count": 0,
            "conversation_count": 0,
        }
    )

    for invoice in posted:
        customer_id = invoice.get("customer_organization_id")

        if customer_id:
            values[str(customer_id)]["revenue"] += float(
                invoice.get("total_amount", 0) or 0
            )

    for credit in credits:
        customer_id = credit.get("customer_organization_id")

        if customer_id:
            values[str(customer_id)]["credits"] += float(
                credit.get("amount", 0) or 0
            )

    incidents = await find_docs(
        records.c.record_type == "incident",
        records.c.created_at >= start,
        records.c.created_at < end,
        limit=200000,
    )


    for incident in incidents:
        customer_id = incident.get("customer_organization_id")

        if not customer_id:
            continue

        bucket = values[str(customer_id)]
        bucket["incident_count"] += 1
        bucket["support_cost"] += rate_map.get("INCIDENT", 0.0)

    conversations = await q.find(pg, omnichannel_conversations, *conds(omnichannel_conversations, {
            "created_at": {
                "$gte": start,
                "$lt": end,
            },
        }), limit=200000)

    for conversation in conversations:
        customer_id = conversation.get("customer_organization_id")

        if not customer_id:
            continue

        bucket = values[str(customer_id)]
        bucket["conversation_count"] += 1
        bucket["support_cost"] += rate_map.get("CONVERSATION", 0.0)

    snapshots = []

    for customer_id, bucket in values.items():
        net_revenue = bucket["revenue"] - bucket["credits"]
        contribution = net_revenue - bucket["support_cost"]
        margin_percent = (
            contribution / net_revenue * 100.0
            if net_revenue > 0
            else None
        )

        result = await q.insert(pg, customer_profitability_snapshots, {
                "customer_organization_id": customer_id,
                "period_start": start,
                "period_end": end,
                "currency": currency,
                **bucket,
                "net_revenue": net_revenue,
                "contribution_margin": contribution,
                "contribution_margin_percent": margin_percent,
                "generated_by": actor_id,
                "created_at": now,
            })

        snapshots.append(
            {
                "snapshot_id": str(result["_id"]),
                "customer_organization_id": customer_id,
                "net_revenue": net_revenue,
                "support_cost": bucket["support_cost"],
                "contribution_margin": contribution,
                "contribution_margin_percent": margin_percent,
            }
        )

    return {
        "items": snapshots,
        "total": len(snapshots),
    }

