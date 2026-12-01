"""Tables of `communication_orchestration` (REVIEWED 2026-10-30, phase 4).

Columns for every field the code filters, sorts, counts, joins or updates on its own (and the unique keys); nested and free-form parts stay in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


communication_channel_policies = doc_table(
    "communication_channel_policies",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_communication_channel_policies_tenant_id_key", 'tenant_id', 'key', unique=True),
)

communication_locales = doc_table(
    "communication_locales",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("locale", Str),
    Column("template_key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_communication_locales_tenant_id_locale_template_key", 'tenant_id', 'locale', 'template_key', unique=True),
)

communication_orchestration_runs = doc_table(
    "communication_orchestration_runs",
    Column("channel_policy_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("locale", Str),
    Column("message_id", Str),
    Column("queued_notification_ids", Json),
    Index("ix_communication_orchestration_runs_tenant_id_message__8c751bc9", 'tenant_id', 'message_id', 'created_at'),
)

customer_incident_messages = doc_table(
    "customer_incident_messages",
    Column("channel", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("major_incident_id", Str),
    Column("message", Str),
    Column("published_at", When),
    Column("published_by", Str),
    Column("state", Str),
    Column("subject", Str),
    Column("template_key", Str),
    Column("updated_at", When),
    Index("ix_customer_incident_messages_tenant_id_major_incident_3936aedf", 'tenant_id', 'major_incident_id', 'created_at'),
)
