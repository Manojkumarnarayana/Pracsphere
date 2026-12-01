from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.status_maintenance_windows import status_maintenance_events, status_maintenance_windows

COLLECTION = "status_maintenance_windows"
EVENT_COLLECTION = "status_maintenance_events"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize(row: dict[str, Any] | None):
    if row is None:
        return None

    output = dict(row)

    if "_id" in output:
        output["id"] = str(
            output.pop(
                "_id"
            )
        )

    return output


async def list_records(
    limit: int = 100,
):
    pg = await current_pg()
    cursor = await q.find(pg, status_maintenance_windows, order_by=status_maintenance_windows.c.updated_at.desc().nulls_last(), limit=min(
            max(
                limit,
                1,
            ),
            500,
        ))

    rows = cursor

    return [
        serialize(
            row
        )
        for row in rows
    ]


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

    await q.upsert(pg, status_maintenance_windows, match={
            "key": key,
        }, set_={
                "key": key,
                "name": str(
                    payload[
                        "name"
                    ]
                ).strip(),
                "state": str(
                    payload.get(
                        "state",
                        "active",
                    )
                ),
                "metadata": dict(
                    payload.get(
                        "metadata",
                        {},
                    )
                ),
                "updated_at": now,
            }, set_on_insert={
                "created_at": now,
            })

    return serialize(
        await q.get(pg, status_maintenance_windows, status_maintenance_windows.c.key == key)
    )


async def record_decision(
    *,
    key: str,
    decision: str,
    reason: str | None,
):
    pg = await current_pg()
    row = await q.get(pg, status_maintenance_windows, status_maintenance_windows.c.key == key)

    if row is None:
        raise KeyError(
            key
        )

    transitions = {
        "approve": "approved",
        "reject": "rejected",
        "request_changes": "changes_requested",
        "activate": "active",
        "deactivate": "inactive",
        "promote": "promotion_requested",
        "rollback": "rollback_requested",
        "acknowledge": "acknowledged",
    }

    previous = str(
        row.get(
            "state",
            "active",
        )
    )

    next_state = transitions[
        decision
    ]

    now = utcnow()

    await q.update_one(pg, status_maintenance_windows, status_maintenance_windows.c.id == str(row[
                "_id"
            ]), set_={
                "state": next_state,
                "updated_at": now,
            })

    event = {
        "resource_key": key,
        "previous_state": previous,
        "next_state": next_state,
        "decision": decision,
        "reason": reason,
        "created_at": now,
    }

    if EVENT_COLLECTION == COLLECTION:
        await q.update_one(pg, status_maintenance_windows, status_maintenance_windows.c.id == str(row[
                    "_id"
                ]), push={
                    "decision_history": event,
                })
    else:
        await q.insert(pg, status_maintenance_events, event)

    return serialize(
        await q.get(pg, status_maintenance_windows, status_maintenance_windows.c.id == str(row[
                    "_id"
                ]))
    )
