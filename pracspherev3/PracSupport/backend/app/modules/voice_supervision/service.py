from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.realtime_voice import realtime_voice_sessions
from app.db.tables.voice_supervision import streaming_audio_events, voice_supervisor_commands


async def create_command(
    *,
    session_id: str,
    payload,
    actor_id: str,
):
    pg = await current_pg()
    if not is_object_id(
        session_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Realtime voice session not found",
        )

    session = await q.get(pg, realtime_voice_sessions, realtime_voice_sessions.c.id == str(session_id))

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Realtime voice session not found",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, voice_supervisor_commands, {
            "session_id":
                session_id,
            "command":
                payload.command,
            "message":
                payload.message,
            "target_user_id":
                payload.target_user_id
                or
                session.get(
                    "user_id"
                ),
            "state":
                "queued",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, voice_supervisor_commands, voice_supervisor_commands.c.id == str(result["_id"]))
    ) or {}


async def claim_commands(
    *,
    session_id: str,
    user_id: str,
):
    pg = await current_pg()
    rows = await q.find(pg, voice_supervisor_commands, voice_supervisor_commands.c.session_id == session_id, voice_supervisor_commands.c.target_user_id.in_([
                    user_id,
                    None,
                ]), voice_supervisor_commands.c.state == "queued", order_by=voice_supervisor_commands.c.created_at.asc().nulls_first(), limit=100)

    now = datetime.now(UTC)
    output = []

    for row in rows:
        await q.update_one(pg, voice_supervisor_commands, voice_supervisor_commands.c.id == str(row[
                        "_id"
                    ]), voice_supervisor_commands.c.state == "queued", set_={
                    "state":
                        "delivered",
                    "delivered_at":
                        now,
                    "updated_at":
                        now,
                })

        output.append(
            serialize(
                row
            ) or {}
        )

    return output


async def record_audio_event(
    payload,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    result = await q.insert(pg, streaming_audio_events, {
            **payload.model_dump(),
            "user_id":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, streaming_audio_events, streaming_audio_events.c.id == str(result["_id"]))
    ) or {}

