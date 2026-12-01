from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.query import DESCENDING
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.routing_experiment_analytics import (
    routing_experiment_analytics,
    routing_experiment_metric_snapshots,
)

COLLECTION = "routing_experiment_analytics"
EVENT_COLLECTION = "routing_experiment_metric_snapshots"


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
    cursor = (await q.find(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {}), order_by=order(routing_experiment_analytics, [("updated_at", DESCENDING)]), limit=min(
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

    await q.upsert(pg, routing_experiment_analytics, match=match_of({
            "key": key,
        }), **update_args(routing_experiment_analytics, {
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
        await q.get(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {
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
    row = await q.get(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {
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

    await q.update_one(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {
            "_id": row[
                "_id"
            ],
        }), **update_args(routing_experiment_analytics, {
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
        await q.update_one(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {
                "_id": row[
                    "_id"
                ],
            }), **update_args(routing_experiment_analytics, {
                "$push": {
                    "decision_history": event,
                },
            }))
    else:
        await q.insert(pg, routing_experiment_metric_snapshots, event)

    return serialize(
        await q.get(pg, routing_experiment_analytics, *conds(routing_experiment_analytics, {
                "_id": row[
                    "_id"
                ],
            }))
    )
