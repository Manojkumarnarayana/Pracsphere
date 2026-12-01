import hashlib

from fastapi import (
    APIRouter,
    Depends,
    WebSocket,
    WebSocketDisconnect,
)

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.realtime_voice.schema import VoiceSessionCreate
from app.modules.realtime_voice.service import (
    append_event,
    create_session,
    get_session,
    relay_gateway_event,
    verify_token,
)
from app.modules.voice_gateway.service import gateway_offer as batch31_gateway_offer
from app.modules.streaming_intelligence.service import process_stream_event
from app.modules.tenancy.scope import (
    tenant_scope,
)
from app.db import query as q
from app.db.engine import current_pg, pg_session
from app.db.tables.realtime_voice import realtime_voice_tokens


router = APIRouter(
    prefix="/realtime-voice",
    tags=["Realtime Voice"],
)


@router.post("/sessions", status_code=201)
async def session(
    payload: VoiceSessionCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.use"
        )
    ),
):
    return await create_session(
        payload,
        user.id,
    )


@router.get("/sessions/{session_id}")
async def session_detail(
    session_id: str,
    _user: AuthUser = Depends(
        require_any_permission(
            "voice.use"
        )
    ),
):
    item = await get_session(
        session_id,
    )

    return {
        **{
            key: value
            for key, value in item.items()
            if key != "_id"
        },
        "id":
            str(
                item[
                    "_id"
                ]
            ),
    }


@router.websocket("/ws/{session_id}")
async def voice_socket(
    websocket: WebSocket,
    session_id: str,
):
    # a websocket has no request unit of work: every database step below runs in its own short one
    token = websocket.query_params.get(
        "token"
    )

    if not token:
        await websocket.close(
            code=4401
        )
        return

    try:
        claims = verify_token(
            token
        )
    except Exception:
        await websocket.close(
            code=4401
        )
        return

    if claims.get(
        "sid"
    ) != session_id:
        await websocket.close(
            code=4403
        )
        return

    tenant_id = str(
        claims.get(
            "tenant_id",
            ""
        )
    )

    tenant_key = str(
        claims.get(
            "tenant_key",
            ""
        )
    )

    user_id = str(
        claims.get(
            "user_id",
            ""
        )
    )

    role = str(
        claims.get(
            "role",
            "user",
        )
    )

    if not tenant_id or not tenant_key or not user_id:
        await websocket.close(
            code=4401
        )
        return

    with tenant_scope(
        tenant_id,
        tenant_key,
        user_id=
            user_id,
        workspace_role=
            role,
    ):
        token_hash = hashlib.sha256(
            token.encode(
                "utf-8"
            )
        ).hexdigest()

        async with pg_session():
            stored = await q.get(
                await current_pg(),
                realtime_voice_tokens,
                realtime_voice_tokens.c.session_id == session_id,
                realtime_voice_tokens.c.token_hash == token_hash,
            )

        if stored is None:
            await websocket.close(
                code=4401
            )
            return

        try:
            async with pg_session():
                await get_session(
                    session_id,
                )
        except Exception:
            await websocket.close(
                code=4404
            )
            return

        await websocket.accept()

        await websocket.send_json(
            {
                "type":
                    "session.ready",
                "session_id":
                    session_id,
            }
        )

        try:
            while True:
                message = await websocket.receive_json()

                event_type = str(
                    message.get(
                        "type",
                        ""
                    )
                )

                payload = dict(
                    message.get(
                        "payload",
                        {},
                    )
                )

                if event_type in {
                    "offer",
                    "answer",
                    "ice",
                    "hangup",
                    "hold",
                    "resume",
                }:
                    async with pg_session():
                        event = await append_event(
                            session_id=
                                session_id,
                            user_id=
                                user_id,
                            kind=
                                event_type,
                            payload=
                                payload,
                        )

                    if event_type == "offer":
                        gateway_result = await batch31_gateway_offer(
                            session_id=
                                session_id,
                            offer=
                                payload,
                            remote_number=
                                payload.get(
                                    "remote_number"
                                ),
                        )

                        answer = (
                            gateway_result.get(
                                "answer"
                            )
                            if gateway_result
                            else None
                        )

                        if answer:
                            await websocket.send_json(
                                {
                                    "type":
                                        "gateway.answer",
                                    "answer":
                                        answer,
                                    "gateway_key": (
                                        gateway_result.get(
                                            "gateway_key"
                                        )
                                        if gateway_result
                                        else None
                                    ),
                                }
                            )

                    elif event_type in {
                        "ice",
                        "hangup",
                        "hold",
                        "resume",
                    }:
                        gateway_response = await relay_gateway_event(
                            session_id=
                                session_id,
                            kind=
                                event_type,
                            payload=
                                payload,
                        )

                        if gateway_response:
                            await websocket.send_json(
                                {
                                    "type":
                                        "gateway.signal",
                                    "payload":
                                        gateway_response,
                                }
                            )

                    await websocket.send_json(
                        {
                            "type":
                                "signal.ack",
                            "event":
                                event,
                        }
                    )

                    continue

                if event_type in {
                    "transcript.partial",
                    "transcript.final",
                }:
                    result = await process_stream_event(
                        session_id=
                            session_id,
                        call_id=
                            payload.get(
                                "call_id"
                            ),
                        user_id=
                            user_id,
                        event_type=
                            event_type,
                        payload=
                            payload,
                    )

                    await websocket.send_json(
                        {
                            "type":
                                "coaching.update",
                            "payload":
                                result,
                        }
                    )

                    continue

                if event_type == "ping":
                    await websocket.send_json(
                        {
                            "type":
                                "pong"
                        }
                    )
                    continue

                await websocket.send_json(
                    {
                        "type":
                            "error",
                        "detail":
                            "Unsupported realtime event",
                    }
                )

        except WebSocketDisconnect:
            async with pg_session():
                await append_event(
                    session_id=
                        session_id,
                    user_id=
                        user_id,
                    kind=
                        "disconnect",
                    payload={},
                )