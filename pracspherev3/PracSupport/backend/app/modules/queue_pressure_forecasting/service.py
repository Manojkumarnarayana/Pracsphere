from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.query import DESCENDING
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.queue_pressure_forecasting import queue_pressure_forecast_profiles, queue_pressure_forecast_snapshots

COLLECTION = "queue_pressure_forecast_profiles"
EVENT_COLLECTION = "queue_pressure_forecast_snapshots"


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
    cursor = (await q.find(pg, queue_pressure_forecast_profiles, order_by=order(queue_pressure_forecast_profiles, [("updated_at", DESCENDING)]), limit=min(
            max(
                int(
                    limit
                ),
                1,
            ),
            500,
        )))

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

    await q.upsert(pg, queue_pressure_forecast_profiles, match=match_of({
            "key": key,
        }), **update_args(queue_pressure_forecast_profiles, {
            "$set": {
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
            },
            "$setOnInsert": {
                "created_at": now,
            },
        }))

    return serialize(
        await q.get(pg, queue_pressure_forecast_profiles, *conds(queue_pressure_forecast_profiles, {
                "key": key,
            }))
    )


async def record_decision(
    *,
    key: str,
    decision: str,
    reason: str | None,
):
    pg = await current_pg()
    row = await q.get(pg, queue_pressure_forecast_profiles, *conds(queue_pressure_forecast_profiles, {
            "key": key,
        }))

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
        "close": "closed",
    }

    previous = str(
        row.get(
            "state",
            "active",
        )
    )

    next_state = states[
        decision
    ]

    now = utcnow()

    await q.update_one(pg, queue_pressure_forecast_profiles, *conds(queue_pressure_forecast_profiles, {
            "_id": row[
                "_id"
            ],
        }), **update_args(queue_pressure_forecast_profiles, {
            "$set": {
                "state": next_state,
                "updated_at": now,
            },
        }))

    event = {
        "resource_key": key,
        "previous_state": previous,
        "next_state": next_state,
        "decision": decision,
        "reason": reason,
        "created_at": now,
    }

    if EVENT_COLLECTION == COLLECTION:
        await q.update_one(pg, queue_pressure_forecast_profiles, *conds(queue_pressure_forecast_profiles, {
                "_id": row[
                    "_id"
                ],
            }), **update_args(queue_pressure_forecast_profiles, {
                "$push": {
                    "decision_history": event,
                },
            }))
    else:
        await q.insert(pg, queue_pressure_forecast_snapshots, event)

    return serialize(
        await q.get(pg, queue_pressure_forecast_profiles, *conds(queue_pressure_forecast_profiles, {
                "_id": row[
                    "_id"
                ],
            }))
    )
