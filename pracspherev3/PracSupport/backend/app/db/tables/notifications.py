"""Tables of notifications and the PracSphere portal hooks (REVIEWED 2026-10-29, phase 1).

Operations notifications (`modules/notifications`):
- `notification_policies`: who is told about which events. Tenant-scoped: `install_settings_crud` adds it to
  TENANT_SCOPED_COLLECTIONS at import, so it is scoped per tenant at runtime. `event_types`/`severities` are lists.
- `notifications`: one row per queued internal/webhook notification. Tenant-scoped since gap1 P0-04 (was global).
  `dedupe_key` is unique when set (partial unique index).

Notification center (`modules/notification_center` plus ~17 producer modules):
- `notification_templates`, `notification_preferences`, `notification_deliveries`, `notification_outbox`: tenant.
  The outbox is written by many modules with different shapes: the shared scalars are columns, each producer's
  nested `payload`/`metadata` and its free-form text fields (subject, message, body, destination, to, ...) stay in
  `data`.

PracSphere client portal (`modules/pracsphere_portal`), all global:
- `pracsphere_hub_outbox`: ticket events for PracHub; the row id IS the event id (UUIDv5), so an event is queued
  once (insert ... on conflict do nothing). The event itself is `payload` in `data`.
- `pracsphere_sync_state`: the collector cursor, one row with id "hub".
- `pracsphere_idempotency`: responses of portal writes by Idempotency-Key (`response` in `data`).
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Int, Json, Str, When, doc_table

# ---------------- operations notifications ----------------
notification_policies = doc_table(
    "notification_policies",
    Column("key", Str, nullable=False),
    Column("name", Str),
    Column("event_types", Json),
    Column("severities", Json),
    Column("channel", Str),
    Column("target_type", Str),
    Column("target_key", Str),
    Column("webhook_url", Str),
    Column("active", Bool),
    Column("created_by", Str),
    Column("updated_by", Str),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_notification_policies_key", "tenant_id", "key", unique=True),
    Index("ix_notification_policies_target", "tenant_id", "target_type", "target_key"),
)

notifications = doc_table(
    "notifications",
    Column("event_type", Str),
    Column("severity", Str),
    Column("channel", Str),
    Column("target_type", Str),
    Column("target_key", Str),
    Column("resolved_user_id", Str),
    Column("webhook_url", Str),
    Column("title", Str),
    Column("message", Str),
    Column("state", Str),
    Column("source_type", Str),
    Column("source_id", Str),
    Column("attempt_count", Int),
    Column("last_error", Str),
    Column("dedupe_key", Str),
    Column("created_at", When),
    Column("delivered_at", When),
    Column("read_at", When),
    Index("ux_notifications_dedupe_key", "tenant_id", "dedupe_key", unique=True),  # NULLs do not collide (was sparse)
    Index("ix_notifications_state_created_at", "tenant_id", "state", "created_at"),
    Index("ix_notifications_resolved_user_id_created_at", "tenant_id", "resolved_user_id", "created_at"),
    Index("ix_notifications_source", "tenant_id", "source_type", "source_id"),
)

# ---------------- notification center ----------------
notification_templates = doc_table(
    "notification_templates",
    Column("key", Str, nullable=False),
    Column("name", Str),
    Column("channel", Str),
    Column("subject_template", Str),
    Column("body_template", Str),
    Column("active", Bool),
    Column("created_by", Str),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_notification_templates_tenant_id_key", "tenant_id", "key", unique=True),
)

notification_preferences = doc_table(
    "notification_preferences",
    Column("user_id", Str, nullable=False),
    Column("event_type", Str, nullable=False),
    Column("channels", Json),
    Column("muted", Bool),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_notification_preferences_tenant_id_user_id_event_type", "tenant_id", "user_id", "event_type", unique=True),
)

notification_outbox = doc_table(
    "notification_outbox",
    Column("type", Str),
    Column("event_type", Str),
    Column("channel", Str),
    Column("recipient", Str),
    Column("recipient_key", Str),
    Column("template_key", Str),
    Column("state", Str),
    Column("attempts", Int),
    Column("next_attempt_at", When),
    Column("last_attempt_at", When),
    Column("source", Str),
    Column("source_id", Str),
    Column("created_by", Str),
    Column("tenant_key", Str),  # public customer sign-up / reset rows (written outside a request tenant)
    Column("delivery_status", Str),  # communication_delivery receipts
    Column("delivery_updated_at", When),
    Column("retry_requested_at", When),
    Column("dead_letter_requeued_at", When),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ix_notification_outbox_state","tenant_id", "state", "next_attempt_at"),
    Index("ix_notification_outbox_state_created", "tenant_id", "state", "created_at"),
)

notification_deliveries = doc_table(
    "notification_deliveries",
    Column("outbox_id", Str),
    Column("event_type", Str),
    Column("recipient", Str),
    Column("recipient_user_id", Str),
    Column("channel", Str),
    Column("provider", Str),
    Column("state", Str),
    Column("created_by", Str),
    Column("attempted_at", When),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ix_notification_deliveries_recipient", "tenant_id", "recipient", "created_at"),
    Index("ix_notification_deliveries_recipient_user", "tenant_id", "recipient_user_id", "created_at"),
)

# ---------------- PracSphere client portal ----------------
pracsphere_hub_outbox = doc_table(
    "pracsphere_hub_outbox",
    Column("attempts", Int, nullable=False, default=0),
    Column("last_error", Str),
    Column("created_at", When),
    Column("next_attempt_at", When),
    Column("sent_at", When),
    Index("ix_pracsphere_hub_outbox_due", "sent_at", "next_attempt_at"),
    tenant=False,
)

pracsphere_sync_state = doc_table(
    "pracsphere_sync_state",
    Column("cursor", When),
    Column("full", Bool),
    Column("updated_at", When),
    tenant=False,
)

pracsphere_idempotency = doc_table(
    "pracsphere_idempotency",
    Column("key", Str, nullable=False),
    Column("created_at", When),
    Index("ux_pracsphere_idempotency_key", "key", unique=True),
    tenant=False,
)
