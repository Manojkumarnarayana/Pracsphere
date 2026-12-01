import os
from datetime import UTC, datetime

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, update_args
from app.db.tables.livekit_admin import livekit_admin_events, livekit_dispatch_rules, livekit_sip_trunks


def _credentials():
    url = os.getenv(
        "LIVEKIT_URL"
    )

    api_key = os.getenv(
        "LIVEKIT_API_KEY"
    )

    api_secret = os.getenv(
        "LIVEKIT_API_SECRET"
    )

    if not url or not api_key or not api_secret:
        raise RuntimeError(
            "LIVEKIT_URL, LIVEKIT_API_KEY and LIVEKIT_API_SECRET are required"
        )

    return (
        url,
        api_key,
        api_secret,
    )


async def create_trunk(payload, actor_id: str):
    pg = await current_pg()
    try:
        from livekit import api
        from livekit.protocol.sip import (
            CreateSIPOutboundTrunkRequest,
            SIPOutboundTrunkInfo,
        )
    except Exception as exc:
        raise RuntimeError(
            "LiveKit administration requires the livekit-api Python package"
        ) from exc

    url, api_key, api_secret = _credentials()

    auth_username = (
        os.getenv(
            payload.auth_username_env_key
        )
        if payload.auth_username_env_key
        else None
    )

    auth_password = (
        os.getenv(
            payload.auth_password_env_key
        )
        if payload.auth_password_env_key
        else None
    )

    trunk_info = SIPOutboundTrunkInfo(
        name=
            payload.name,
        address=
            payload.address,
        numbers=
            payload.numbers,
        auth_username=
            auth_username,
        auth_password=
            auth_password,
    )

    request = CreateSIPOutboundTrunkRequest(
        trunk=
            trunk_info
    )

    client = api.LiveKitAPI(
        url=
            url,
        api_key=
            api_key,
        api_secret=
            api_secret,
    )

    try:
        created = await client.sip.create_sip_outbound_trunk(
            request
        )
    finally:
        await client.aclose()

    trunk_id = getattr(
        created,
        "sip_trunk_id",
        None,
    ) or getattr(
        created,
        "trunk_id",
        None,
    )

    now = datetime.now(UTC)

    await q.upsert(pg, livekit_sip_trunks, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(livekit_sip_trunks, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "external_trunk_id":
                    trunk_id,
                "state":
                    "created",
                "provider_repr":
                    str(
                        created
                    ),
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

    await q.insert(pg, livekit_admin_events, {
            "event_type":
                "trunk.created",
            "key":
                payload.key.upper(),
            "external_id":
                trunk_id,
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, livekit_sip_trunks, *conds(livekit_sip_trunks, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


async def create_dispatch_rule(payload, actor_id: str):
    pg = await current_pg()
    try:
        from livekit import api
    except Exception as exc:
        raise RuntimeError(
            "LiveKit administration requires the livekit-api Python package"
        ) from exc

    url, api_key, api_secret = _credentials()

    rule_type = payload.rule_type.lower()

    if rule_type == "direct":
        rule = api.SIPDispatchRule(
            dispatch_rule_direct=
                api.SIPDispatchRuleDirect(
                    room_name=
                        payload.room_name
                        or
                        "pracsupport-inbound",
                    pin=
                        payload.pin
                        or
                        "",
                )
        )

    elif rule_type == "callee":
        rule = api.SIPDispatchRule(
            dispatch_rule_callee=
                api.SIPDispatchRuleCallee(
                    room_prefix=
                        payload.room_prefix
                        or
                        "number-",
                    randomize=
                        False,
                )
        )

    else:
        rule = api.SIPDispatchRule(
            dispatch_rule_individual=
                api.SIPDispatchRuleIndividual(
                    room_prefix=
                        payload.room_prefix
                        or
                        "caller-",
                )
        )

    info = api.SIPDispatchRuleInfo(
        rule=
            rule,
        name=
            payload.name,
        trunk_ids=
            payload.trunk_ids,
    )

    request = api.CreateSIPDispatchRuleRequest(
        dispatch_rule=
            info
    )

    client = api.LiveKitAPI(
        url=
            url,
        api_key=
            api_key,
        api_secret=
            api_secret,
    )

    try:
        created = await client.sip.create_sip_dispatch_rule(
            request
        )
    finally:
        await client.aclose()

    rule_id = getattr(
        created,
        "sip_dispatch_rule_id",
        None,
    ) or getattr(
        created,
        "dispatch_rule_id",
        None,
    )

    now = datetime.now(UTC)

    await q.upsert(pg, livekit_dispatch_rules, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(livekit_dispatch_rules, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "external_rule_id":
                    rule_id,
                "state":
                    "created",
                "provider_repr":
                    str(
                        created
                    ),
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

    await q.insert(pg, livekit_admin_events, {
            "event_type":
                "dispatch_rule.created",
            "key":
                payload.key.upper(),
            "external_id":
                rule_id,
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, livekit_dispatch_rules, *conds(livekit_dispatch_rules, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


async def list_remote_trunks():
    try:
        from livekit import api
        from livekit.protocol.sip import ListSIPOutboundTrunkRequest
    except Exception as exc:
        raise RuntimeError(
            "LiveKit administration requires the livekit-api Python package"
        ) from exc

    url, api_key, api_secret = _credentials()

    client = api.LiveKitAPI(
        url=
            url,
        api_key=
            api_key,
        api_secret=
            api_secret,
    )

    try:
        response = await client.sip.list_sip_outbound_trunk(
            ListSIPOutboundTrunkRequest()
        )
    finally:
        await client.aclose()

    return {
        "provider_repr":
            str(
                response
            )
    }

