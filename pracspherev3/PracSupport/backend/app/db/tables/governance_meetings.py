"""Tables of `governance_meetings` (REVIEWED 2026-10-30, phase 4).

- `governance_meetings_events` (tenant): columns created_at, next_state, previous_state, resource_key. Everything else the module stores is kept in `data`.
- `governance_meetings_records` (tenant): columns client_key, created_at, key, project_key, state, updated_at; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


governance_meetings_events = doc_table(
    "governance_meetings_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_governance_meetings_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

governance_meetings_records = doc_table(
    "governance_meetings_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_governance_meetings_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_governance_meetings_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_governance_meetings_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_governance_meetings_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
)
