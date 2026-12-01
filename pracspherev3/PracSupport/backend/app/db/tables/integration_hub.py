"""Tables of `integration_hub` (REVIEWED 2026-10-30, phase 4).

- `integration_actions` (tenant): columns active, key, name; unique per tenant (key). Everything else the module stores is kept in `data`.
- `integration_connections` (tenant): columns active, key, name; unique per tenant (key). Everything else the module stores is kept in `data`.
- `integration_execution_logs` (tenant): columns action_key, completed_at, error, started_at, status, status_code. Everything else the module stores is kept in `data`.
- `webhook_deliveries` (tenant): columns attempts, created_at, delivered_at, event_id, event_name, last_error, max_attempts, next_attempt_at, secret_key, status, status_code, subscription_key, target_url, updated_at, webhook_key. Everything else the module stores is kept in `data`.
- `webhook_event_receipts` (tenant): columns created_at, event_id, receipt_key, subscription_key; unique per tenant (receipt_key). Everything else the module stores is kept in `data`.
- `webhook_subscriptions` (tenant): columns active, key, name; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


integration_actions = doc_table(
    "integration_actions",
    Column("active", Bool),
    Column("key", Str),
    Column("name", Str),
    Index("ux_integration_actions_tenant_id_key", 'tenant_id', 'key', unique=True),
)

integration_connections = doc_table(
    "integration_connections",
    Column("active", Bool),
    Column("key", Str),
    Column("name", Str),
    Index("ux_integration_connections_tenant_id_key", 'tenant_id', 'key', unique=True),
)

integration_execution_logs = doc_table(
    "integration_execution_logs",
    Column("action_key", Str),
    Column("completed_at", When),
    Column("error", Str),
    Column("started_at", When),
    Column("status", Str),
    Column("status_code", Int),
    Index("ix_integration_execution_logs_action_key_started_at", 'action_key', 'started_at'),
)

webhook_deliveries = doc_table(
    "webhook_deliveries",
    Column("attempts", Int),
    Column("created_at", When),
    Column("delivered_at", When),
    Column("event_id", Str),
    Column("event_name", Str),
    Column("last_error", Str),
    Column("max_attempts", Int),
    Column("next_attempt_at", When),
    Column("secret_key", Str),
    Column("status", Str),
    Column("status_code", Int),
    Column("subscription_key", Str),
    Column("target_url", Str),
    Column("updated_at", When),
    Column("webhook_key", Str),
    Index("ix_webhook_deliveries_status_next_attempt_at", 'status', 'next_attempt_at'),
)

webhook_event_receipts = doc_table(
    "webhook_event_receipts",
    Column("created_at", When),
    Column("event_id", Str),
    Column("receipt_key", Str),
    Column("subscription_key", Str),
    Index("ux_webhook_event_receipts_tenant_id_receipt_key", 'tenant_id', 'receipt_key', unique=True),
)

webhook_subscriptions = doc_table(
    "webhook_subscriptions",
    Column("active", Bool),
    Column("key", Str),
    Column("name", Str),
    Index("ux_webhook_subscriptions_tenant_id_key", 'tenant_id', 'key', unique=True),
)
