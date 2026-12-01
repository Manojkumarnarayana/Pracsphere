from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.evidence_retention_governance import evidence_retention_governance_events as EVENTS, evidence_retention_governance_profiles as RECORDS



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

    rows = await q.find(pg, RECORDS, order_by=RECORDS.c.updated_at.desc(), limit=min(
            max(
                int(
                    limit
                ),
                1,
            ),
            500,
        ))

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

    await q.upsert(pg, RECORDS, match={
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
        await q.get(pg, RECORDS, RECORDS.c.key == key)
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

    await q.update_one(pg, RECORDS, RECORDS.c.id == str(row[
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

    await q.insert(pg, EVENTS, event)

    return serialize(
        await q.get_by_id(pg, RECORDS, row[
                    "_id"
                ])
    )
