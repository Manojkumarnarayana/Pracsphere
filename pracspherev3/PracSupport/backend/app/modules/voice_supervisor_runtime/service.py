from datetime import UTC, datetime
from types import SimpleNamespace

from app.modules.voice_offer_runtime.service import (
    ingest_runtime_event,
    supervisor_payload,
)
from app.db.compat import dict_conds
from app.db import query as q
from app.db.base import metadata
from app.db.tables.asterisk_runtime import asterisk_events
from app.db.tables.janus_runtime import janus_events
from app.db.engine import current_pg
from app.db.tables.voice_supervisor_runtime import voice_runtime_adapter_events, voice_runtime_adapter_offsets
from app.db.compat import conds, order
from app.db.tables.voice_offer_runtime import voice_runtime_call_state, voice_supervisor_events


PG_SOURCES = {
    "asterisk_events": asterisk_events,
    "janus_events": janus_events,
}

SOURCE_COLLECTIONS = {
    "livekit": "livekit_admin_events",
    "asterisk": "asterisk_events",
    "janus": "janus_events",
}


def _event_value(row: dict):
    return str(
        row.get("event_type")
        or row.get("type")
        or row.get("event")
        or row.get("kind")
        or "unknown"
    )


def _call_id(row: dict):
    for key in (
        "call_id",
        "session_id",
        "channel_id",
        "participant_id",
        "bridge_id",
    ):
        value = row.get(key)

        if value:
            return str(value)

    return None


async def ingest_source(source: str, limit: int = 500):
    pg = await current_pg()
    collection_name = SOURCE_COLLECTIONS[source]
    offset = await q.get(pg, voice_runtime_adapter_offsets, voice_runtime_adapter_offsets.c.source == source)

    last_created = (
        offset.get("last_created_at")
        if offset
        else None
    )

    query = {}

    if last_created:
        query["created_at"] = {
            "$gt": last_created,
        }

    source_table = PG_SOURCES.get(collection_name, metadata.tables.get(collection_name))

    if source_table is not None:
        rows = await q.find(
            pg,
            source_table,
            *dict_conds(source_table, query),
            order_by=source_table.c.created_at.asc().nulls_first(),
            limit=limit,
        )
    else:  # no table for this source
        rows = []

    processed = 0
    newest = last_created

    for row in rows:
        call_id = _call_id(
            row
        )

        if not call_id:
            newest = row.get(
                "created_at",
                newest,
            )
            continue

        payload = SimpleNamespace(
            source=source,
            event_type=_event_value(row),
            call_id=call_id,
            agent_user_id=(
                str(
                    row.get(
                        "agent_user_id"
                    )
                )
                if row.get(
                    "agent_user_id"
                )
                else None
            ),
            payload={
                key: value
                for key, value in row.items()
                if key != "_id"
            },
        )

        await ingest_runtime_event(
            payload,
            "voice-runtime-adapter",
        )

        await q.insert(pg, voice_runtime_adapter_events, {
                "source":
                    source,
                "source_event_id":
                    str(
                        row[
                            "_id"
                        ]
                    ),
                "call_id":
                    call_id,
                "event_type":
                    payload.event_type,
                "created_at":
                    datetime.now(UTC),
            })

        processed += 1
        newest = row.get(
            "created_at",
            newest,
        )

    if newest:
        await q.upsert(pg, voice_runtime_adapter_offsets, match={
                "source":
                    source
            }, set_={
                    "last_created_at":
                        newest,
                    "updated_at":
                        datetime.now(UTC),
                }, set_on_insert={
                    "created_at":
                        datetime.now(UTC),
                })

    return processed


async def run_adapters(source: str = "all", limit: int = 500):
    sources = (
        list(
            SOURCE_COLLECTIONS
        )
        if source == "all"
        else [
            source
        ]
    )

    unknown = [
        value
        for value in sources
        if value not in SOURCE_COLLECTIONS
    ]

    if unknown:
        raise ValueError(
            "Unknown voice adapter source: "
            +
            ",".join(
                unknown
            )
        )

    results = {}

    for value in sources:
        results[
            value
        ] = await ingest_source(
            value,
            limit,
        )

    return {
        "processed":
            results,
        "total":
            sum(
                results.values()
            ),
    }


async def wallboard():
    pg = await current_pg()
    summary = await supervisor_payload()

    recent_calls = await q.find(pg, voice_runtime_call_state, order_by=order(voice_runtime_call_state, [("updated_at", -1)]), limit=50)

    recent_events = await q.find(pg, voice_supervisor_events, order_by=order(voice_supervisor_events, [("created_at", -1)]), limit=100)

    return {
        **summary,
        "calls": [
            {
                "id":
                    str(
                        row[
                            "_id"
                        ]
                    ),
                "call_id":
                    row.get(
                        "call_id"
                    ),
                "state":
                    row.get(
                        "state"
                    ),
                "source":
                    row.get(
                        "source"
                    ),
                "agent_user_id":
                    row.get(
                        "agent_user_id"
                    ),
                "updated_at":
                    row.get(
                        "updated_at"
                    ),
            }
            for row in recent_calls
        ],
        "recent_event_count":
            len(
                recent_events
            ),
    }

