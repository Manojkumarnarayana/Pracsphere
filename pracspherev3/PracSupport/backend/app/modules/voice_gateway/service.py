import asyncio
import base64
import hashlib
import hmac
import json
import os
import time
import urllib.request
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.voice_gateway import turn_credential_issuances, voice_gateway_adapters, voice_gateway_health


async def upsert_adapter(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, voice_gateway_adapters, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(voice_gateway_adapters, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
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

    return serialize(
        await q.get(pg, voice_gateway_adapters, *conds(voice_gateway_adapters, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


async def upsert_turn_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, voice_gateway_adapters, match=match_of({
            "key":
                (
                    "TURN-POLICY-"
                    +
                    payload.key.upper()
                )
        }), **update_args(voice_gateway_adapters, {
            "$set": {
                "adapter_type":
                    "turn_policy",
                "policy_key":
                    payload.key.upper(),
                "stun_urls":
                    payload.stun_urls,
                "turn_urls":
                    payload.turn_urls,
                "shared_secret_env_key":
                    payload.shared_secret_env_key,
                "ttl_seconds":
                    payload.ttl_seconds,
                "active":
                    payload.active,
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "key":
                    (
                        "TURN-POLICY-"
                        +
                        payload.key.upper()
                    ),
                "priority":
                    9999,
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, voice_gateway_adapters, *conds(voice_gateway_adapters, {
                "key":
                    (
                        "TURN-POLICY-"
                        +
                        payload.key.upper()
                    )
            }))
    ) or {}


async def issue_ice_credentials(user_id: str):
    pg = await current_pg()
    policy = await q.get(pg, voice_gateway_adapters, *conds(voice_gateway_adapters, {
            "adapter_type":
                "turn_policy",
            "active":
                True,
        }), order_by=order(voice_gateway_adapters, [
            (
                "priority",
                1,
            )
        ]))

    if policy is None:
        return {
            "iceServers": []
        }

    ice_servers = []

    stun_urls = policy.get(
        "stun_urls",
        [],
    )

    if stun_urls:
        ice_servers.append(
            {
                "urls":
                    stun_urls
            }
        )

    turn_urls = policy.get(
        "turn_urls",
        [],
    )

    if turn_urls:
        secret_key = policy.get(
            "shared_secret_env_key"
        )

        secret = (
            os.getenv(
                secret_key
            )
            if secret_key
            else None
        )

        if secret:
            ttl = int(
                policy.get(
                    "ttl_seconds",
                    3600,
                )
            )

            expires = (
                int(
                    time.time()
                )
                +
                ttl
            )

            username = (
                str(
                    expires
                )
                +
                ":"
                +
                user_id
            )

            digest = hmac.new(
                secret.encode(
                    "utf-8"
                ),
                username.encode(
                    "utf-8"
                ),
                hashlib.sha1,
            ).digest()

            credential = base64.b64encode(
                digest
            ).decode(
                "ascii"
            )

            ice_servers.append(
                {
                    "urls":
                        turn_urls,
                    "username":
                        username,
                    "credential":
                        credential,
                }
            )

            await q.insert(pg, turn_credential_issuances, {
                    "user_id":
                        user_id,
                    "policy_key":
                        policy.get(
                            "policy_key"
                        ),
                    "expires_at_epoch":
                        expires,
                    "created_at":
                        datetime.now(UTC),
                })
        else:
            ice_servers.append(
                {
                    "urls":
                        turn_urls
                }
            )

    return {
        "iceServers":
            ice_servers
    }


def _request_json(
    url: str,
    *,
    method: str = "GET",
    body: dict | None = None,
    secret: str | None = None,
    timeout: int = 10,
):
    headers = {
        "Accept":
            "application/json",
    }

    data = None

    if body is not None:
        headers[
            "Content-Type"
        ] = "application/json"

        data = json.dumps(
            body
        ).encode(
            "utf-8"
        )

    if secret:
        headers[
            "Authorization"
        ] = (
            "Bearer "
            +
            secret
        )

    request = urllib.request.Request(
        url,
        data=
            data,
        method=
            method,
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


async def check_gateway(adapter: dict):
    pg = await current_pg()
    secret_key = adapter.get(
        "secret_env_key"
    )

    secret = (
        os.getenv(
            secret_key
        )
        if secret_key
        else None
    )

    url = (
        adapter[
            "base_url"
        ].rstrip(
            "/"
        )
        +
        str(
            adapter.get(
                "health_path",
                "/health",
            )
        )
    )

    now = datetime.now(UTC)

    try:
        payload = await asyncio.to_thread(
            _request_json,
            url,
            secret=
                secret,
            timeout=
                5,
        )

        healthy = True
        error = None

    except Exception as exc:
        payload = {}
        healthy = False
        error = str(
            exc
        )

    await q.upsert(pg, voice_gateway_health, match=match_of({
            "gateway_key":
                adapter[
                    "key"
                ]
        }), **update_args(voice_gateway_health, {
            "$set": {
                "healthy":
                    healthy,
                "payload":
                    payload,
                "error":
                    error,
                "checked_at":
                    now,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "gateway_key":
                    adapter[
                        "key"
                    ],
                "created_at":
                    now,
            },
        }))

    return {
        "gateway_key":
            adapter[
                "key"
            ],
        "healthy":
            healthy,
        "error":
            error,
    }


async def select_gateway():
    pg = await current_pg()
    adapters = await q.find(pg, voice_gateway_adapters, *conds(voice_gateway_adapters, {
            "active":
                True,
            "adapter_type": {
                "$in": [
                    "livekit_sip",
                    "janus",
                    "asterisk_webrtc",
                    "generic",
                ]
            },
        }), order_by=order(voice_gateway_adapters, [("priority", 1)]), limit=100)

    if not adapters:
        return None

    for adapter in adapters:
        health = await q.get(pg, voice_gateway_health, *conds(voice_gateway_health, {
                "gateway_key":
                    adapter[
                        "key"
                    ],
                "healthy":
                    True,
            }))

        if health:
            return adapter

    return adapters[
        0
    ]


async def gateway_offer(
    *,
    session_id: str,
    offer: dict,
    remote_number: str | None,
):
    gateway = await select_gateway()

    if gateway is None:
        return None

    secret_key = gateway.get(
        "secret_env_key"
    )

    secret = (
        os.getenv(
            secret_key
        )
        if secret_key
        else None
    )

    url = (
        gateway[
            "base_url"
        ].rstrip(
            "/"
        )
        +
        gateway.get(
            "offer_path",
            "/webrtc/offer",
        )
    )

    payload = await asyncio.to_thread(
        _request_json,
        url,
        method=
            "POST",
        body={
            "session_id":
                session_id,
            "offer":
                offer,
            "remote_number":
                remote_number,
            "adapter_type":
                gateway[
                    "adapter_type"
                ],
        },
        secret=
            secret,
        timeout=
            30,
    )

    return {
        "gateway_key":
            gateway[
                "key"
            ],
        "answer":
            payload.get(
                "answer"
            ),
        "raw":
            payload,
    }

