"""Tables of `commercial_project_metadata` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


commercial_project_metadata_events = doc_table(
    "commercial_project_metadata_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_commercial_project_metadata_events_tenant_id_resour_1b659409", 'tenant_id', 'resource_key', 'created_at'),
)

commercial_project_metadata_records = doc_table(
    "commercial_project_metadata_records",
    Column("source_system", Str),
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("last_synced_at", When),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_commercial_project_metadata_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_commercial_project_metadata_records_tenant_id_proje_53531186", 'tenant_id', 'project_key', 'state'),
    Index("ix_commercial_project_metadata_records_tenant_id_clien_721c95c1", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_commercial_project_metadata_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
    Index("ix_commercial_project_metadata_records_tenant_id_s_a9a061fd", 'tenant_id', 'source_system', 'last_synced_at'),
)
