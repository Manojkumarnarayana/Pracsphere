"""Tables of `client_acceptance` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


client_acceptance_events = doc_table(
    "client_acceptance_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_client_acceptance_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

client_acceptance_records = doc_table(
    "client_acceptance_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("deliverable_key", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("severity", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_client_acceptance_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_client_acceptance_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_client_acceptance_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_client_acceptance_records_tenant_id_deliverable_key_2b6841be", 'tenant_id', 'deliverable_key', 'updated_at'),
    Index("ix_client_acceptance_records_tenant_id_severity_updated_at", 'tenant_id', 'severity', 'updated_at'),
)
