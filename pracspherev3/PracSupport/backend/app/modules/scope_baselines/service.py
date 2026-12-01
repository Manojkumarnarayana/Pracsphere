from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import query as q
from app.db.compat import dict_conds, group_count
from app.db.engine import current_pg
from app.db.tables.scope_baselines import scope_baselines_events as EVENTS, scope_baselines_records as RECORDS



def utcnow() -> datetime:
    return datetime.now(
        timezone.utc
    )


def serialize(
    row: dict[str, Any] | None,
):
    if row is None:
        return None

    output = dict(
        row
    )

    if "_id" in output:
        output[
            "id"
        ] = str(
            output.pop(
                "_id"
            )
        )

    return output


async def list_records(
    *,
    limit: int = 100,
    state: str | None = None,
    project_key: str | None = None,
    client_key: str | None = None,
):
    pg = await current_pg()
    query: dict[str, Any] = {}

    if state:
        query["state"] = state

    if project_key:
        query["project_key"] = project_key

    if client_key:
        query["client_key"] = client_key


    rows = await q.find(pg, RECORDS, *dict_conds(RECORDS, query), order_by=RECORDS.c.updated_at.desc(), limit=min(
                max(
                    int(limit),
                    1,
                ),
                500,
            ))

    return [
        serialize(row)
        for row in rows
    ]


async def get_record(
    key: str,
):
    pg = await current_pg()
    return serialize(
        await q.get(pg, RECORDS, RECORDS.c.key == key)
    )


async def upsert_record(
    payload: dict[str, Any],
):
    pg = await current_pg()
    key = str(
        payload[
            "key"
        ]
    ).strip()

    now = utcnow()
    values = dict(
        payload
    )

    values[
        "key"
    ] = key

    values[
        "name"
    ] = str(
        payload[
            "name"
        ]
    ).strip()

    values[
        "state"
    ] = str(
        payload.get(
            "state",
            "active",
        )
    )

    values[
        "updated_at"
    ] = now

    await q.upsert(pg, RECORDS, match={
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
    row = await q.get(pg, RECORDS, RECORDS.c.key == key)

    if row is None:
        raise KeyError(
            key
        )

    states = {
        "approve": "approved",
        "reject": "rejected",
        "request_changes": "changes_requested",
        "activate": "active",
        "deactivate": "inactive",
        "acknowledge": "acknowledged",
        "recommend": "recommended",
        "accept": "accepted",
        "close": "closed",
        "archive": "archived",
    }

    previous_state = str(
        row.get(
            "state",
            "active",
        )
    )

    next_state = states[
        decision
    ]

    now = utcnow()

    await q.update_one(pg, RECORDS, RECORDS.c.id == str(row[
                "_id"
            ]), set_={
                "state": next_state,
                "updated_at": now,
            })

    await q.insert(pg, EVENTS, {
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

    rows = await q.find(pg, EVENTS, EVENTS.c.resource_key == key, order_by=EVENTS.c.created_at.desc(), limit=min(
                max(
                    int(limit),
                    1,
                ),
                500,
            ))

    return [
        serialize(row)
        for row in rows
    ]


async def state_summary():
    pg = await current_pg()

    cursor = await group_count(pg, RECORDS, "state")

    rows = cursor

    return [
        {
            "state": row.get(
                "_id"
            ),
            "count": int(
                row.get(
                    "count",
                    0,
                )
            ),
        }
        for row in rows
    ]
