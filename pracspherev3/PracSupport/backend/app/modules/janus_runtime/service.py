import asyncio
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, update_args
from app.db.tables.janus_runtime import janus_events, janus_registrations, janus_sessions


def _json_request(
    url: str,
    *,
    method: str = "POST",
    body: dict | None = None,
    timeout: int = 30,
):
    data = (
        json.dumps(
            body
            or
            {}
        ).encode(
            "utf-8"
        )
        if body is not None
        else None
    )

    headers = {
        "Accept":
            "application/json",
    }

    if body is not None:
        headers[
            "Content-Type"
        ] = "application/json"

    request = urllib.request.Request(
        url,
        method=
            method,
        data=
            data,
        headers=
            headers,
    )

    with urllib.request.urlopen(
        request,
        timeout=
            timeout,
    ) as response:
        raw = response.read()

        if not raw:
            return {}

        return json.loads(
            raw.decode(
                "utf-8"
            )
        )


async def create_registration(payload, actor_id: str):
    pg = await current_pg()
    secret_value = os.getenv(
        payload.secret_env_key
    )

    if not secret_value:
        raise RuntimeError(
            (
                "Janus SIP secret environment variable missing: "
                +
                payload.secret_env_key
            )
        )

    base = payload.base_url.rstrip(
        "/"
    )

    create = await asyncio.to_thread(
        _json_request,
        (
            base
            +
            "/janus"
        ),
        body={
            "janus":
                "create",
            "transaction":
                secrets.token_hex(
                    8
                ),
        },
    )

    session_id = (
        create.get(
            "data",
            {}
        ).get(
            "id"
        )
    )

    if not session_id:
        raise RuntimeError(
            "Janus session creation failed"
        )

    attach = await asyncio.to_thread(
        _json_request,
        (
            base
            +
            "/janus/"
            +
            str(
                session_id
            )
        ),
        body={
            "janus":
                "attach",
            "plugin":
                "janus.plugin.sip",
            "transaction":
                secrets.token_hex(
                    8
                ),
        },
    )

    handle_id = (
        attach.get(
            "data",
            {}
        ).get(
            "id"
        )
    )

    if not handle_id:
        raise RuntimeError(
            "Janus SIP plugin attach failed"
        )

    register_body = {
        "request":
            "register",
        "username":
            payload.sip_uri,
        "secret":
            secret_value,
        "authuser":
            payload.username,
    }

    if payload.registrar:
        register_body[
            "registrar"
        ] = payload.registrar

    if payload.display_name:
        register_body[
            "display_name"
        ] = payload.display_name

    if payload.proxy:
        register_body[
            "proxy"
        ] = payload.proxy

    response = await asyncio.to_thread(
        _json_request,
        (
            base
            +
            "/janus/"
            +
            str(
                session_id
            )
            +
            "/"
            +
            str(
                handle_id
            )
        ),
        body={
            "janus":
                "message",
            "body":
                register_body,
            "transaction":
                secrets.token_hex(
                    8
                ),
        },
    )

    now = datetime.now(UTC)

    await q.upsert(pg, janus_registrations, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(janus_registrations, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "secret_env_key":
                    payload.secret_env_key,
                "session_id":
                    str(
                        session_id
                    ),
                "handle_id":
                    str(
                        handle_id
                    ),
                "state":
                    "registering",
                "register_response":
                    response,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    await q.insert(pg, janus_sessions, {
            "registration_key":
                payload.key.upper(),
            "base_url":
                payload.base_url,
            "session_id":
                str(
                    session_id
                ),
            "handle_id":
                str(
                    handle_id
                ),
            "state":
                "active",
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, janus_registrations, *conds(janus_registrations, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


async def poll_once(session: dict):
    pg = await current_pg()
    base = session[
        "base_url"
    ].rstrip(
        "/"
    )

    session_id = session[
        "session_id"
    ]

    query = urllib.parse.urlencode(
        {
            "rid":
                int(
                    time.time()
                    *
                    1000
                ),
            "maxev":
                10,
        }
    )

    url = (
        base
        +
        "/janus/"
        +
        str(
            session_id
        )
        +
        "?"
        +
        query
    )

    try:
        response = await asyncio.to_thread(
            _json_request,
            url,
            method=
                "GET",
            timeout=
                35,
        )
    except Exception as exc:
        response = {
            "janus":
                "poll_error",
            "error":
                str(
                    exc
                ),
        }

    now = datetime.now(UTC)

    events = (
        response
        if isinstance(
            response,
            list,
        )
        else [
            response
        ]
    )

    stored = 0

    for event in events:
        if not isinstance(
            event,
            dict,
        ):
            continue

        await q.insert(pg, janus_events, {
                "registration_key":
                    session.get(
                        "registration_key"
                    ),
                "session_id":
                    str(
                        session_id
                    ),
                "handle_id":
                    session.get(
                        "handle_id"
                    ),
                "janus_type":
                    event.get(
                        "janus"
                    ),
                "event":
                    event,
                "created_at":
                    now,
            })

        plugin_data = (
            event.get(
                "plugindata",
                {}
            ).get(
                "data",
                {}
            )
        )

        result = plugin_data.get(
            "result",
            {}
        )

        event_name = (
            result.get(
                "event"
            )
            if isinstance(
                result,
                dict,
            )
            else None
        )

        if event_name:
            await q.update_one(pg, janus_registrations, *conds(janus_registrations, {
                    "key":
                        session.get(
                            "registration_key"
                        )
                }), **update_args(janus_registrations, {
                    "$set": {
                        "last_event":
                            event_name,
                        "last_event_at":
                            now,
                        "state": (
                            "registered"
                            if event_name == "registered"
                            else event_name
                        ),
                        "updated_at":
                            now,
                    }
                }))

        stored += 1

    return stored


async def poll_active():
    pg = await current_pg()
    sessions = await q.find(pg, janus_sessions, *conds(janus_sessions, {
            "state":
                "active"
        }), limit=1000)

    total = 0

    for session in sessions:
        total += await poll_once(
            session,
        )

    return total

