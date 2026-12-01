"""Tables of `cross_project_dependencies` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


cross_project_dependencies_events = doc_table(
    "cross_project_dependencies_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_cross_project_dependencies_events_tenant_id_resourc_ad56be3d", 'tenant_id', 'resource_key', 'created_at'),
)

cross_project_dependencies_records = doc_table(
    "cross_project_dependencies_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("portfolio_key", Str),
    Column("program_key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_cross_project_dependencies_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_cross_project_dependencies_records_tenant_id_progra_530369ae", 'tenant_id', 'program_key', 'state'),
    Index("ix_cross_project_dependencies_records_tenant_id_portfo_d615a943", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_cross_project_dependencies_records_tenant_id_projec_90fd1e8f", 'tenant_id', 'project_key', 'updated_at'),
    Index("ix_cross_project_dependencies_records_tenant_id_client_ba7013c8", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_cross_project_dependencies_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
