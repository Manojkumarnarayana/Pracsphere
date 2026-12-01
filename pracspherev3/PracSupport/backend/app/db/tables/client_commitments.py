"""Tables of `client_commitments` (REVIEWED 2026-10-30, phase 4).

- `client_commitments_events` (tenant): columns created_at, next_state, previous_state, resource_key. Everything else the module stores is kept in `data`.
- `client_commitments_records` (tenant): columns client_key, created_at, key, project_key, state, updated_at; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


client_commitments_events = doc_table(
    "client_commitments_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_client_commitments_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

client_commitments_records = doc_table(
    "client_commitments_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_client_commitments_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_client_commitments_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_client_commitments_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_client_commitments_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
)
