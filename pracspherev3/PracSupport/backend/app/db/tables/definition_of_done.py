"""Tables of `definition_of_done` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


definition_of_done_events = doc_table(
    "definition_of_done_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_definition_of_done_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

definition_of_done_records = doc_table(
    "definition_of_done_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("deliverable_key", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("severity", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_definition_of_done_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_definition_of_done_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_definition_of_done_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_definition_of_done_records_tenant_id_deliverable_ke_2f0a41f4", 'tenant_id', 'deliverable_key', 'updated_at'),
    Index("ix_definition_of_done_records_tenant_id_severity_updated_at", 'tenant_id', 'severity', 'updated_at'),
)
