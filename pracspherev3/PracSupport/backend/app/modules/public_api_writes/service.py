import hashlib
import json
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.db import query as q
from app.db.compat import insert_unique
from app.db.engine import current_pg
from app.db.tables.requests import service_requests
from app.modules.devops.service import serialize
from app.modules.sla_entitlements.service import resolve_entitlement
from app.platform.records.repository import insert_doc
from app.db.tables.public_api_writes import api_idempotency_keys
from app.db.tables.customer_experience import customer_communications


def request_hash(
    operation: str,
    payload: dict,
):
    canonical = json.dumps(
        {
            "operation":
                operation,
            "payload":
                payload,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(
            ",",
            ":",
        ),
        default=str,
    )

    return hashlib.sha256(
        canonical.encode(
            "utf-8"
        )
    ).hexdigest()


async def begin_idempotent(
    *,
    key: str,
    operation: str,
    payload: dict,
):
    pg = await current_pg()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key header is required",
        )

    if key.startswith(
        "__internal__:"
    ):
        raise HTTPException(
            status_code=400,
            detail="Idempotency-Key uses a reserved prefix",
        )

    digest = request_hash(
        operation,
        payload,
    )

    now = datetime.now(UTC)

    existing = await q.get(pg, api_idempotency_keys, api_idempotency_keys.c.idempotency_key == key)

    if existing:
        if existing.get(
            "request_hash"
        ) != digest:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key was already used with a different request",
            )

        if existing.get(
            "state"
        ) == "completed":
            return {
                "replayed":
                    True,
                "response":
                    existing.get(
                        "response"
                    ),
            }

        if existing.get(
            "state"
        ) == "failed":
            await q.update_one(pg, api_idempotency_keys, api_idempotency_keys.c.id == str(existing[
                            "_id"
                        ]), set_={
                        "state":
                            "processing",
                        "error":
                            None,
                        "updated_at":
                            now,
                    })

            return {
                "replayed":
                    False,
                "response":
                    None,
            }

        raise HTTPException(
            status_code=409,
            detail="Idempotent request is already in progress",
        )

    document = {
        "idempotency_key":
            key,
        "operation":
            operation,
        "request_hash":
            digest,
        "state":
            "processing",
        "expires_at":
            now
            +
            timedelta(
                days=7
            ),
        "created_at":
            now,
        "updated_at":
            now,
    }

    try:
        await insert_unique(pg, api_idempotency_keys, document)
    except IntegrityError:
        concurrent = await q.get(pg, api_idempotency_keys, api_idempotency_keys.c.idempotency_key == key)

        if (
            concurrent
            and
            concurrent.get(
                "request_hash"
            )
            ==
            digest
            and
            concurrent.get(
                "state"
            )
            ==
            "completed"
        ):
            return {
                "replayed":
                    True,
                "response":
                    concurrent.get(
                        "response"
                    ),
            }

        raise HTTPException(
            status_code=409,
            detail="Idempotent request is already in progress",
        )

    return {
        "replayed":
            False,
        "response":
            None,
    }


async def complete_idempotent(
    *,
    key: str,
    response: dict,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.update_one(pg, api_idempotency_keys, api_idempotency_keys.c.idempotency_key == key, set_={
                "state":
                    "completed",
                "response":
                    response,
                "completed_at":
                    now,
                "updated_at":
                    now,
            })


async def fail_idempotent(
    *,
    key: str,
    error: str,
):
    pg = await current_pg()
    await q.update_one(pg, api_idempotency_keys, api_idempotency_keys.c.idempotency_key == key, set_={
                "state":
                    "failed",
                "error":
                    error,
                "updated_at":
                    datetime.now(
                        UTC
                    ),
            })


async def _next_number(
    prefix: str,
    key: str,
):
    pg = await current_pg()
    counter = await q.upsert(
        pg,
        api_idempotency_keys,
        match={"idempotency_key": "__internal__:counter:" + key},
        inc={"counter_value": 1},
        set_on_insert={
            "operation": "counter",
            "request_hash": "counter",
            "state": "counter",
            "expires_at": None,
            "created_at": datetime.now(UTC),
        },
    )

    return (
        prefix
        +
        f"{int(counter.get('counter_value', 1)):07d}"
    )


async def create_incident(
    payload,
    *,
    actor_id: str,
):
    decision = await resolve_entitlement(
        customer_organization_id=
            payload.customer_organization_id,
        user_id=
            None,
        requested_priority=
            payload.priority,
        service_key=
            payload.service_key,
        enforce=
            True,
    )

    now = datetime.now(UTC)

    number = await _next_number(
        "INCAPI",
        "incident",
    )

    created = await insert_doc(
        {
            "record_type":
                "incident",
            "number":
                number,
            "short_description":
                payload.short_description,
            "description":
                payload.description,
            "priority":
                decision[
                    "priority"
                ],
            "state":
                "new",
            "channel":
                "api",
            "customer_organization_id":
                payload.customer_organization_id,
            "service_key":
                payload.service_key,
            "caller_email":
                payload.caller_email,
            "entitlement_key":
                decision[
                    "entitlement_key"
                ],
            "support_level":
                decision[
                    "support_level"
                ],
            "sla_response_multiplier":
                decision[
                    "response_multiplier"
                ],
            "sla_resolution_multiplier":
                decision[
                    "resolution_multiplier"
                ],
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        }
    )

    return serialize(
        created
    ) or {}


async def create_request(
    payload,
    *,
    actor_id: str,
):
    await resolve_entitlement(
        customer_organization_id=
            payload.customer_organization_id,
        user_id=
            payload.requested_for_user_id,
        requested_priority=
            None,
        service_key=
            payload.catalog_item_key,
        enforce=
            True,
    )

    now = datetime.now(UTC)

    number = await _next_number(
        "REQAPI",
        "request",
    )

    inserted = await q.insert(
        await current_pg(),
        service_requests,
        {
            "number":
                number,
            "catalog_item_key":
                payload.catalog_item_key.upper(),
            "short_description":
                payload.short_description,
            "customer_organization_id":
                payload.customer_organization_id,
            "requested_for_user_id":
                payload.requested_for_user_id,
            "variables":
                payload.variables,
            "state":
                "new",
            "channel":
                "api",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        }
    )

    return serialize(
        inserted
    ) or {}


async def create_communication(
    payload,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    result = await q.insert(pg, customer_communications, {
            "record_type":
                payload.record_type,
            "record_identifier":
                payload.record_identifier,
            "channel":
                "api",
            "subject":
                payload.subject,
            "message":
                payload.message,
            "visible_to_customer":
                True,
            "actor_id":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    return serialize(
        await q.get(pg, customer_communications, customer_communications.c.id == str(result["_id"]))
    ) or {}

