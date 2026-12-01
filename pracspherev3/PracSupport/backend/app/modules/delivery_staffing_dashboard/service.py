from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.delivery_staffing_dashboard import delivery_staffing_dashboard_events, delivery_staffing_dashboard_records
from app.db import tenancy
from sqlalchemy import func, select

COLLECTION = "delivery_staffing_dashboard_records"
EVENT_COLLECTION = "delivery_staffing_dashboard_events"
INDEX_PREFIX = "b61_12"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize(row: dict[str, Any] | None):
    if row is None:
        return None

    output = dict(row)

    if "_id" in output:
        output["id"] = str(
            output.pop("_id")
        )

    return output


async def list_records(
    *,
    limit: int = 100,
    state: str | None = None,
    project_key: str | None = None,
    employee_id: str | None = None,
):
    pg = await current_pg()
    query = []

    if state:
        query.append(delivery_staffing_dashboard_records.c.state == state)

    if project_key:
        query.append(delivery_staffing_dashboard_records.c.project_key == project_key)

    if employee_id:
        query.append(delivery_staffing_dashboard_records.c.employee_id == employee_id)

    cursor = (
        await q.find(pg, delivery_staffing_dashboard_records, *query, order_by=delivery_staffing_dashboard_records.c.updated_at.desc().nulls_last(), limit=min(
                max(int(limit), 1),
                500,
            ))
    )

    rows = cursor

    return [
        serialize(row)
        for row in rows
    ]


async def get_record(
    key: str,
):
    pg = await current_pg()
    return serialize(
        await q.get(pg, delivery_staffing_dashboard_records, delivery_staffing_dashboard_records.c.key == key)
    )


async def upsert_record(
    payload: dict[str, Any],
):
    pg = await current_pg()
    key = str(
        payload["key"]
    ).strip()

    now = utcnow()
    values = dict(payload)

    values["key"] = key
    values["name"] = str(
        payload["name"]
    ).strip()

    values["state"] = str(
        payload.get(
            "state",
            "active",
        )
    )

    values["updated_at"] = now

    await q.upsert(pg, delivery_staffing_dashboard_records, match={
            "key": key,
        }, set_=values, set_on_insert={
                "created_at": now,
            })

    return await get_record(
        key,
    )


async def record_decision(
    *,
    key: str,
    decision: str,
    reason: str | None,
):
    pg = await current_pg()
    row = await q.get(pg, delivery_staffing_dashboard_records, delivery_staffing_dashboard_records.c.key == key)

    if row is None:
        raise KeyError(key)

    states = {
        "approve": "approved",
        "reject": "rejected",
        "request_changes": "changes_requested",
        "activate": "active",
        "deactivate": "inactive",
        "acknowledge": "acknowledged",
        "recommend": "recommended",
        "close": "closed",
        "archive": "archived",
    }

    previous_state = str(
        row.get(
            "state",
            "active",
        )
    )

    next_state = states[decision]
    now = utcnow()

    await q.update_one(pg, delivery_staffing_dashboard_records, delivery_staffing_dashboard_records.c.id == str(row["_id"]), set_={
                "state": next_state,
                "updated_at": now,
            })

    await q.insert(pg, delivery_staffing_dashboard_events, {
            "resource_key": key,
            "previous_state": previous_state,
            "next_state": next_state,
            "decision": decision,
            "reason": reason,
            "created_at": now,
        })

    return await get_record(
        key,
    )


async def history(
    key: str,
    *,
    limit: int = 100,
):
    pg = await current_pg()
    cursor = (
        await q.find(pg, delivery_staffing_dashboard_events, delivery_staffing_dashboard_events.c.resource_key == key, order_by=delivery_staffing_dashboard_events.c.created_at.desc().nulls_last(), limit=min(
                max(int(limit), 1),
                500,
            ))
    )

    rows = cursor

    return [
        serialize(row)
        for row in rows
    ]


async def state_summary():
    pg = await current_pg()
    col = delivery_staffing_dashboard_records.c.state
    stmt = select(col, func.count()).where(tenancy.where(delivery_staffing_dashboard_records)).group_by(col).order_by(func.count().desc())
    rows = [{"_id": r[0], "count": r[1]} for r in (await pg.execute(stmt)).all()]
    return [
        {
            "state": row.get("_id"),
            "count": int(
                row.get(
                    "count",
                    0,
                )
            ),
        }
        for row in rows
    ]
