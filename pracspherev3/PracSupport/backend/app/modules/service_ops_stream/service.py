import asyncio
import os
import time
from datetime import UTC, datetime, timedelta


from app.modules.devops.service import serialize
from app.modules.service_ops_realtime.service import verify_token
from app.modules.tenancy.scope import tenant_scope
from app.db import query as q
from app.db.engine import current_pg, pg_session
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.service_ops_stream import service_ops_operator_presence
from app.db.tables.service_ops_rules import service_ops_stream_events


def _sequence():
    return time.time_ns()


async def append_event(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    sequence = _sequence()

    result = await q.insert(pg, service_ops_stream_events, {
            **payload.model_dump(),
            "service_key": payload.service_key.upper() if payload.service_key else None,
            "customer_key": payload.customer_key.upper() if payload.customer_key else None,
            "sequence": sequence,
            "created_by": actor_id,
            "created_at": now,
        })

    return {
        "event_id": str(result["_id"]),
        "sequence": sequence,
    }


async def replay(
    after_sequence: int = 0,
    limit: int = 500,
    event_type: str | None = None,
    category: str | None = None,
    service_key: str | None = None,
):
    pg = await current_pg()
    query = {
        "sequence": {"$gt": after_sequence},
    }

    if event_type:
        query["event_type"] = event_type

    if category:
        query["category"] = category

    if service_key:
        query["service_key"] = service_key.upper()

    rows = await q.find(pg, service_ops_stream_events, *conds(service_ops_stream_events, query), order_by=order(service_ops_stream_events, [("sequence", 1)]), limit=min(max(limit, 1), 2000))

    return {
        "items": [serialize(row) or {} for row in rows],
        "last_sequence": (
            int(rows[-1]["sequence"])
            if rows
            else after_sequence
        ),
    }


async def heartbeat(user_id: str, payload):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, service_ops_operator_presence, match=match_of({
            "user_id": user_id,
            "workspace": payload.workspace,
        }), **update_args(service_ops_operator_presence, {
            "$set": {
                "state": payload.state,
                "last_seen_at": now,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_at": now,
            },
        }))

    return {
        "user_id": user_id,
        "state": payload.state,
        "workspace": payload.workspace,
        "last_seen_at": now,
    }


async def presence():
    pg = await current_pg()
    cutoff = datetime.now(UTC) - timedelta(minutes=2)

    rows = await q.find(pg, service_ops_operator_presence, *conds(service_ops_operator_presence, {
            "last_seen_at": {"$gte": cutoff},
            "state": {"$ne": "offline"},
        }), order_by=order(service_ops_operator_presence, [("last_seen_at", -1)]), limit=1000)

    return {
        "items": [serialize(row) or {} for row in rows],
        "total": len(rows),
    }


async def websocket_loop(
    websocket,
    token_payload,
    after_sequence: int,
    event_type: str | None,
    category: str | None,
    service_key: str | None,
):
    with tenant_scope(
        token_payload["tenant_id"],
        token_payload["tenant_key"],
        user_id=token_payload["user_id"],
        workspace_role="support",
    ):
        cursor_sequence = after_sequence

        while True:
            # one short unit of work per poll (a websocket has no per-request one)
            async with pg_session():
                batch = await replay(
                    after_sequence=cursor_sequence,
                    limit=200,
                    event_type=event_type,
                    category=category,
                    service_key=service_key,
                )

            if batch["items"]:
                cursor_sequence = int(batch["last_sequence"])

                await websocket.send_json(
                    {
                        "type": "service_ops_stream",
                        "items": batch["items"],
                        "last_sequence": cursor_sequence,
                    }
                )
            else:
                await websocket.send_json(
                    {
                        "type": "service_ops_heartbeat",
                        "last_sequence": cursor_sequence,
                    }
                )

            await asyncio.sleep(2)
