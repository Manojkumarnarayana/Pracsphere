"""Tables of `incident_status_access` (REVIEWED 2026-10-30, phase 4).

Columns and indexes checked against the module's filters, sorts and original create_index calls.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


incident_status_access_events = doc_table(
    "incident_status_access_events",
    Column("created_at", When),
    Column("customer_key", Str),
    Column("event_type", Str),
    Column("token_id", Str),
    Index("ix_incident_status_access_events_tenant_id_token_id_created_at", 'tenant_id', 'token_id', 'created_at'),
)

incident_status_access_tokens = doc_table(
    "incident_status_access_tokens",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("expires_at", When),
    Column("name", Str),
    Column("revoked_at", When),
    Column("revoked_by", Str),
    Column("token_hash", Str),
    Index("ux_incident_status_access_tokens_tenant_id_token_hash", 'tenant_id', 'token_hash', unique=True),
)
