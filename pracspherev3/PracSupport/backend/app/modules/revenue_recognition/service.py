from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.accounting_journals import revenue_recognition_entries
from app.db.tables.revenue_recognition import deferred_revenue_balances, revenue_recognition_policies, revenue_recognition_schedules
from app.db.tables.commercial import service_contracts


def _parse(value: str):
    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        result = result.replace(tzinfo=UTC)

    return result.astimezone(UTC)


def _month_start(value: datetime):
    return datetime(
        value.year,
        value.month,
        1,
        tzinfo=UTC,
    )


def _next_month(value: datetime):
    if value.month == 12:
        return datetime(value.year + 1, 1, 1, tzinfo=UTC)

    return datetime(value.year, value.month + 1, 1, tzinfo=UTC)


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, revenue_recognition_policies, match={"key": payload.key.upper()}, set_={
                **payload.model_dump(),
                "key": payload.key.upper(),
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, revenue_recognition_policies, revenue_recognition_policies.c.key == payload.key.upper())
    ) or {}


async def create_schedule(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.contract_id):
        raise HTTPException(status_code=404, detail="Contract not found")

    contract = await q.get(pg, service_contracts, service_contracts.c.id == str(payload.contract_id))

    if contract is None:
        raise HTTPException(status_code=404, detail="Contract not found")

    policy = await q.get(pg, revenue_recognition_policies, revenue_recognition_policies.c.key == payload.policy_key.upper(), revenue_recognition_policies.c.active == True)

    if policy is None:
        raise HTTPException(status_code=404, detail="Revenue recognition policy not found")

    start = _parse(payload.start_date)
    end = _parse(payload.end_date)

    if end <= start:
        raise ValueError("Revenue schedule end must be after start")

    if policy["method"] != "straight_line":
        raise ValueError("Milestone revenue recognition requires explicit milestone support in a later batch")

    periods = []
    cursor = _month_start(start)

    while cursor < end:
        period_end = min(_next_month(cursor), end)
        period_start = max(cursor, start)

        seconds = max(
            1.0,
            (period_end - period_start).total_seconds(),
        )

        periods.append(
            {
                "start": period_start,
                "end": period_end,
                "weight": seconds,
            }
        )

        cursor = _next_month(cursor)

    total_weight = sum(item["weight"] for item in periods)
    now = datetime.now(UTC)

    result = await q.insert(pg, revenue_recognition_schedules, {
            "contract_id": payload.contract_id,
            "policy_key": policy["key"],
            "start_date": start,
            "end_date": end,
            "total_amount": payload.total_amount,
            "currency": payload.currency.upper(),
            "state": "active",
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    schedule_id = str(result["_id"])
    allocated = 0.0

    for index, period in enumerate(periods, start=1):
        if index == len(periods):
            amount = payload.total_amount - allocated
        else:
            amount = payload.total_amount * period["weight"] / total_weight
            allocated += amount

        await q.insert(pg, revenue_recognition_entries, {
                "schedule_id": schedule_id,
                "contract_id": payload.contract_id,
                "sequence": index,
                "period_start": period["start"],
                "period_end": period["end"],
                "amount": amount,
                "currency": payload.currency.upper(),
                "state": "scheduled",
                "created_at": now,
            })

    await q.upsert(pg, deferred_revenue_balances, match={
            "contract_id": payload.contract_id,
            "schedule_id": schedule_id,
        }, set_={
                "currency": payload.currency.upper(),
                "original_amount": payload.total_amount,
                "recognized_amount": 0.0,
                "deferred_amount": payload.total_amount,
                "updated_at": now,
            }, set_on_insert={
                "created_at": now,
            })

    return {
        "schedule_id": schedule_id,
        "period_count": len(periods),
        "total_amount": payload.total_amount,
    }


async def recognize_due():
    pg = await current_pg()
    now = datetime.now(UTC)

    entries = await q.find(pg, revenue_recognition_entries, revenue_recognition_entries.c.state == "scheduled", revenue_recognition_entries.c.period_end <= now, order_by=revenue_recognition_entries.c.period_end.asc().nulls_first(), limit=100000)

    recognized = 0

    for entry in entries:
        await q.update_one(pg, revenue_recognition_entries, revenue_recognition_entries.c.id == str(entry["_id"]), set_={
                    "state": "recognized",
                    "recognized_at": now,
                    "updated_at": now,
                })

        await q.update_one(pg, deferred_revenue_balances, deferred_revenue_balances.c.contract_id == entry["contract_id"], deferred_revenue_balances.c.schedule_id == entry["schedule_id"], inc={
                    "recognized_amount": float(entry["amount"]),
                    "deferred_amount": -float(entry["amount"]),
                }, set_={
                    "updated_at": now,
                })

        recognized += 1

    return recognized

