"""Tables of `client_dependencies` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


client_dependencies_events = doc_table(
    "client_dependencies_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_client_dependencies_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

client_dependencies_records = doc_table(
    "client_dependencies_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_client_dependencies_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_client_dependencies_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_client_dependencies_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_client_dependencies_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
)
