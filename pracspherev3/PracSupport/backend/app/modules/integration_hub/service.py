import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urljoin

import httpx
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.modules.devops.service import serialize
from app.modules.integration_hub.schema import (
    IntegrationActionCreate,
    IntegrationConnectionCreate,
    WebhookSubscriptionCreate,
)
from app.modules.security_vault.service import decrypt_value
from app.db import query as q
from app.db.compat import insert_unique
from app.db.engine import current_pg
from app.db.tables.integration_hub import integration_actions, integration_connections, integration_execution_logs, webhook_deliveries, webhook_event_receipts, webhook_subscriptions
from app.db.tables.ai_advanced import platform_events
from app.db.tables.ai_platform import vault_secrets


INTEGRATION_MACHINE_KEY = "PRACSUPPORT-INTEGRATION-HUB"


def _get_path(
    document: dict,
    path: str,
):
    current: Any = document

    for part in path.split("."):
        if not isinstance(current, dict):
            return None

        if part not in current:
            return None

        current = current[part]

    return current


def _render_template(
    value: Any,
    input_data: dict,
):
    if isinstance(value, dict):
        return {
            key:
                _render_template(
                    child,
                    input_data,
                )
            for key, child in value.items()
        }

    if isinstance(value, list):
        return [
            _render_template(
                child,
                input_data,
            )
            for child in value
        ]

    if isinstance(value, str):
        if (
            value.startswith("{{input.")
            and
            value.endswith("}}")
        ):
            path = value[
                len("{{input."):
                -2
            ]

            return _get_path(
                input_data,
                path,
            )

        output = value

        marker = "{{input."

        while marker in output:
            start = output.find(
                marker
            )

            end = output.find(
                "}}",
                start,
            )

            if end < 0:
                break

            token = output[
                start:end + 2
            ]

            path = token[
                len(marker):
                -2
            ]

            replacement = _get_path(
                input_data,
                path,
            )

            output = output.replace(
                token,
                str(
                    replacement
                    if replacement is not None
                    else ""
                ),
            )

        return output

    return value


async def _vault_value(
    secret_key: str,
):
    pg = await current_pg()
    document = await q.get(pg, vault_secrets, vault_secrets.c.key == secret_key.upper(), vault_secrets.c.active == True)

    if document is None:
        raise RuntimeError(
            f"Vault secret not found: {secret_key}"
        )

    expires_at = document.get(
        "expires_at"
    )

    if (
        expires_at
        and
        expires_at
        <=
        datetime.now(UTC)
    ):
        raise RuntimeError(
            f"Vault secret expired: {secret_key}"
        )

    allowed = set(
        document.get(
            "allowed_machine_identity_keys",
            [],
        )
    )

    if (
        allowed
        and
        INTEGRATION_MACHINE_KEY
        not in allowed
    ):
        raise RuntimeError(
            (
                f"Vault secret {secret_key} does not allow "
                f"{INTEGRATION_MACHINE_KEY}"
            )
        )

    return decrypt_value(
        document
    )


async def create_connection(
    payload: IntegrationConnectionCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    if (
        payload.auth_type
        in {
            "bearer_vault",
            "header_vault",
        }
        and
        not payload.secret_key
    ):
        raise HTTPException(
            status_code=400,
            detail="secret_key is required for vault-backed authentication",
        )

    if (
        payload.auth_type == "header_vault"
        and
        not payload.header_name
    ):
        raise HTTPException(
            status_code=400,
            detail="header_name is required for header_vault authentication",
        )

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "secret_key": (
            payload.secret_key.upper()
            if payload.secret_key
            else None
        ),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await insert_unique(pg, integration_connections, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Integration connection key already exists",
        ) from exc

    return serialize(
        await q.get(pg, integration_connections, integration_connections.c.id == str(result["_id"]))
    ) or {}


async def list_connections():
    pg = await current_pg()
    documents = await q.find(pg, integration_connections, order_by=integration_connections.c.name.asc().nulls_first(), limit=10000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def create_action(
    payload: IntegrationActionCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    connection = await q.get(pg, integration_connections, integration_connections.c.key == payload.connection_key.upper(), integration_connections.c.active == True)

    if connection is None:
        raise HTTPException(
            status_code=404,
            detail="Active integration connection not found",
        )

    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "connection_key":
            payload.connection_key.upper(),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await insert_unique(pg, integration_actions, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Integration action key already exists",
        ) from exc

    return serialize(
        await q.get(pg, integration_actions, integration_actions.c.id == str(result["_id"]))
    ) or {}


async def list_actions():
    pg = await current_pg()
    documents = await q.find(pg, integration_actions, order_by=integration_actions.c.name.asc().nulls_first(), limit=10000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


async def execute_action(
    *,
    action_key: str,
    input_data: dict,
    actor_id: str,
):
    pg = await current_pg()
    action = await q.get(pg, integration_actions, integration_actions.c.key == action_key.upper(), integration_actions.c.active == True)

    if action is None:
        raise HTTPException(
            status_code=404,
            detail="Active integration action not found",
        )

    connection = await q.get(pg, integration_connections, integration_connections.c.key == action["connection_key"], integration_connections.c.active == True)

    if connection is None:
        raise HTTPException(
            status_code=404,
            detail="Active integration connection not found",
        )

    headers = dict(
        connection.get(
            "default_headers",
            {},
        )
    )

    headers.update(
        action.get(
            "headers",
            {},
        )
    )

    auth_type = connection.get(
        "auth_type",
        "none",
    )

    if auth_type == "bearer_vault":
        secret = await _vault_value(
            connection["secret_key"],
        )

        headers[
            "Authorization"
        ] = (
            f"Bearer {secret}"
        )

    elif auth_type == "header_vault":
        secret = await _vault_value(
            connection["secret_key"],
        )

        headers[
            connection["header_name"]
        ] = secret

    path = _render_template(
        action["path"],
        input_data,
    )

    url = urljoin(
        connection["base_url"].rstrip("/") + "/",
        str(path).lstrip("/"),
    )

    body = _render_template(
        action.get(
            "body_template",
            {},
        ),
        input_data,
    )

    now = datetime.now(UTC)

    log_document = {
        "action_key": action["key"],
        "connection_key": connection["key"],
        "actor_id": actor_id,
        "method": action["method"],
        "url": url,
        "request_body": body,
        "status": "running",
        "started_at": now,
        "completed_at": None,
        "status_code": None,
        "response_body": None,
        "error": None,
        "created_at": now,
    }

    log_result = await q.insert(pg, integration_execution_logs, log_document)

    try:
        async with httpx.AsyncClient(
            timeout=float(
                connection.get(
                    "timeout_seconds",
                    30,
                )
            ),
            verify=bool(
                connection.get(
                    "verify_tls",
                    True,
                )
            ),
            follow_redirects=False,
        ) as client:
            request_kwargs: dict[str, Any] = {
                "method": action["method"],
                "url": url,
                "headers": headers,
            }

            if action["method"] not in {
                "GET",
                "DELETE",
            }:
                request_kwargs["json"] = body

            response = await client.request(
                **request_kwargs
            )

        completed_at = datetime.now(UTC)

        response_text = response.text[
            :50000
        ]

        status = (
            "succeeded"
            if 200 <= response.status_code < 300
            else "failed"
        )

        await q.update_one(pg, integration_execution_logs, integration_execution_logs.c.id == str(log_result["_id"]), set_={
                    "status": status,
                    "status_code": response.status_code,
                    "response_body": response_text,
                    "completed_at": completed_at,
                })

        parsed: Any = response_text

        try:
            parsed = response.json()
        except Exception:
            pass

        result = {
            "status": status,
            "status_code": response.status_code,
            "body": parsed,
            "execution_log_id": str(
                log_result["_id"]
            ),
        }

        if status != "succeeded":
            raise RuntimeError(
                (
                    f"Integration action {action['key']} failed "
                    f"with HTTP {response.status_code}"
                )
            )

        return result

    except Exception as exc:
        await q.update_one(pg, integration_execution_logs, integration_execution_logs.c.id == str(log_result["_id"]), set_={
                    "status": "failed",
                    "error": str(exc),
                    "completed_at": datetime.now(UTC),
                })

        raise


async def create_webhook_subscription(
    payload: WebhookSubscriptionCreate,
    *,
    actor_id: str,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    document = {
        **payload.model_dump(),
        "secret_key": (
            payload.secret_key.upper()
            if payload.secret_key
            else None
        ),
        "created_by": actor_id,
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = await insert_unique(pg, webhook_subscriptions, document)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Webhook subscription key already exists",
        ) from exc

    return serialize(
        await q.get(pg, webhook_subscriptions, webhook_subscriptions.c.id == str(result["_id"]))
    ) or {}


async def list_webhook_subscriptions():
    pg = await current_pg()
    documents = await q.find(pg, webhook_subscriptions, order_by=webhook_subscriptions.c.name.asc().nulls_first(), limit=10000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )


def _event_name(
    event: dict,
):
    return str(
        event.get("event_name")
        or
        event.get("event_type")
        or
        event.get("name")
        or
        ""
    )


async def dispatch_webhook_events():
    pg = await current_pg()
    subscriptions = await q.find(pg, webhook_subscriptions, webhook_subscriptions.c.active == True, limit=5000)

    if not subscriptions:
        return 0

    events = await q.find(pg, platform_events, order_by=platform_events.c.created_at.desc().nulls_last(), limit=1000)

    created = 0

    for event in reversed(events):
        event_name = _event_name(event)

        if not event_name:
            continue

        event_id = str(event["_id"])

        for subscription in subscriptions:
            configured = subscription.get(
                "event_names",
                [],
            )

            if (
                event_name not in configured
                and
                "*" not in configured
            ):
                continue

            receipt_key = (
                f"{subscription['key']}:{event_id}"
            )

            try:
                await insert_unique(pg, webhook_event_receipts, {
                        "receipt_key": receipt_key,
                        "subscription_key":
                            subscription["key"],
                        "event_id": event_id,
                        "created_at": datetime.now(UTC),
                    })
            except IntegrityError:
                continue

            now = datetime.now(UTC)

            await q.insert(pg, webhook_deliveries, {
                    "subscription_key":
                        subscription["key"],
                    "event_id":
                        event_id,
                    "event_name":
                        event_name,
                    "target_url":
                        subscription["target_url"],
                    "payload":
                        serialize(event) or {},
                    "headers":
                        subscription.get(
                            "headers",
                            {},
                        ),
                    "secret_key":
                        subscription.get(
                            "secret_key"
                        ),
                    "max_attempts":
                        int(subscription.get("max_attempts") or 5),
                    "attempts":
                        0,
                    "status":
                        "queued",
                    "next_attempt_at":
                        now,
                    "last_error":
                        None,
                    "status_code":
                        None,
                    "created_at":
                        now,
                    "updated_at":
                        now,
                })

            created += 1

    return created


async def process_webhook_delivery(
    delivery: dict,
):
    pg = await current_pg()
    now = datetime.now(UTC)

    claimed = await q.update_one(
        pg,
        webhook_deliveries,
        webhook_deliveries.c.id == str(delivery["_id"]),
        webhook_deliveries.c.status == "queued",
        webhook_deliveries.c.next_attempt_at <= now,
        set_={"status": "sending", "updated_at": now},
        inc={"attempts": 1},
    )

    if claimed is None:
        return None

    headers = dict(
        claimed.get(
            "headers",
            {},
        )
    )

    payload_bytes = json.dumps(
        claimed["payload"],
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")

    headers[
        "Content-Type"
    ] = "application/json"

    headers[
        "X-PracSupport-Event"
    ] = claimed["event_name"]

    headers[
        "X-PracSupport-Delivery"
    ] = str(claimed["_id"])

    secret_key = claimed.get(
        "secret_key"
    )

    if secret_key:
        secret = await _vault_value(
            secret_key,
        )

        signature = hmac.new(
            secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()

        headers[
            "X-PracSupport-Signature-256"
        ] = (
            f"sha256={signature}"
        )

    try:
        async with httpx.AsyncClient(
            timeout=30,
            verify=True,
            follow_redirects=False,
        ) as client:
            response = await client.post(
                claimed["target_url"],
                content=payload_bytes,
                headers=headers,
            )

        if 200 <= response.status_code < 300:
            await q.update_one(pg, webhook_deliveries, webhook_deliveries.c.id == str(claimed["_id"]), set_={
                        "status": "delivered",
                        "status_code": response.status_code,
                        "delivered_at": datetime.now(UTC),
                        "updated_at": datetime.now(UTC),
                    })

            return {
                "status": "delivered",
                "status_code": response.status_code,
            }

        raise RuntimeError(
            f"Webhook returned HTTP {response.status_code}"
        )

    except Exception as exc:
        attempts = int(
            claimed.get(
                "attempts",
                1,
            )
        )

        max_attempts = int(claimed.get("max_attempts") or 5)

        terminal = attempts >= max_attempts

        delay_seconds = min(
            3600,
            30 * (2 ** max(attempts - 1, 0)),
        )

        await q.update_one(pg, webhook_deliveries, webhook_deliveries.c.id == str(claimed["_id"]), set_={
                    "status": (
                        "failed"
                        if terminal
                        else "queued"
                    ),
                    "last_error": str(exc),
                    "next_attempt_at": (
                        datetime.now(UTC)
                        + timedelta(
                            seconds=delay_seconds
                        )
                    ),
                    "updated_at": datetime.now(UTC),
                })

        return {
            "status": (
                "failed"
                if terminal
                else "queued"
            ),
            "error": str(exc),
        }


async def process_due_webhooks():
    pg = await current_pg()
    deliveries = await q.find(pg, webhook_deliveries, webhook_deliveries.c.status == "queued", webhook_deliveries.c.next_attempt_at <= datetime.now(UTC), order_by=webhook_deliveries.c.created_at.asc().nulls_first(), limit=100)

    processed = 0

    for delivery in deliveries:
        await process_webhook_delivery(
            delivery,
        )

        processed += 1

    return processed


async def list_webhook_deliveries():
    pg = await current_pg()
    documents = await q.find(pg, webhook_deliveries, order_by=webhook_deliveries.c.created_at.desc().nulls_last(), limit=10000)

    return (
        [serialize(document) or {} for document in documents],
        len(documents),
    )

