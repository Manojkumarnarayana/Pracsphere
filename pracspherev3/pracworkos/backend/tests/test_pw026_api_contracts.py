from __future__ import annotations

from uuid import uuid4

import pytest

from app.core.problem_details import AppError
from app.modules.api_contracts.bulk import (
    BulkOperationDefinition,
    bulk_operation_registry,
)
from app.modules.api_contracts.concurrency import (
    parse_version_etag,
    require_if_match,
    version_etag,
)
from app.modules.api_contracts.idempotency import (
    request_hash,
)
from app.modules.api_contracts.openapi_contract import (
    breaking_changes,
    operation_index,
)
from app.modules.api_contracts.pagination import (
    bounded_page_size,
    decode_cursor,
    encode_cursor,
)
from app.modules.api_contracts.schemas import (
    BulkRequest,
)


def test_version_etag_round_trip() -> None:
    value = version_etag(7)
    assert value == 'W/"v7"'
    assert parse_version_etag(value) == 7


def test_require_if_match_rejects_stale_version() -> None:
    with pytest.raises(AppError):
        require_if_match(
            'W/"v2"',
            current_version=3,
        )


def test_cursor_is_signed_and_round_trips() -> None:
    secret = b"test-secret"
    cursor = encode_cursor(
        {"id": str(uuid4()), "created_at": "2026-09-26"},
        secret=secret,
    )

    decoded = decode_cursor(
        cursor,
        secret=secret,
    )

    assert "id" in decoded.values


def test_cursor_tampering_is_rejected() -> None:
    cursor = encode_cursor(
        {"id": "123"},
        secret=b"secret-a",
    )

    with pytest.raises(AppError):
        decode_cursor(
            cursor,
            secret=b"secret-b",
        )


def test_page_size_is_bounded() -> None:
    assert bounded_page_size(9999) == 200

    with pytest.raises(AppError):
        bounded_page_size(0)


def test_request_hash_is_deterministic() -> None:
    first = request_hash(
        method="POST",
        route_key="office.tasks.create",
        payload={"b": 2, "a": 1},
    )
    second = request_hash(
        method="post",
        route_key="office.tasks.create",
        payload={"a": 1, "b": 2},
    )

    assert first == second
    assert len(first) == 64


def test_bulk_contract_is_bounded() -> None:
    with pytest.raises(ValueError):
        BulkRequest(
            items=[
                {
                    "client_id": str(index),
                    "operation": "test",
                    "payload": {},
                }
                for index in range(101)
            ]
        )


def test_bulk_registry_is_explicit() -> None:
    async def handler(session, user_id, workspace_id, payload):
        return payload

    definition = BulkOperationDefinition(
        key="test.operation",
        handler=handler,
    )
    bulk_operation_registry.register(
        definition,
        replace=True,
    )

    assert (
        bulk_operation_registry.get("test.operation")
        is not None
    )
    assert (
        bulk_operation_registry.get("shell.exec")
        is None
    )


def test_openapi_operation_index_detects_duplicates() -> None:
    schema = {
        "paths": {
            "/a": {
                "get": {
                    "operationId": "same",
                    "responses": {"200": {}},
                }
            },
            "/b": {
                "post": {
                    "operationId": "same",
                    "responses": {"201": {}},
                }
            },
        }
    }

    with pytest.raises(ValueError):
        operation_index(schema)


def test_openapi_breaking_change_detects_removed_operation() -> None:
    baseline = {
        "paths": {
            "/a": {
                "get": {
                    "operationId": "getA",
                    "responses": {"200": {}},
                }
            }
        }
    }
    current = {"paths": {}}

    issues = breaking_changes(
        baseline,
        current,
    )

    assert any(
        "removed operationId: getA" in item
        for item in issues
    )
