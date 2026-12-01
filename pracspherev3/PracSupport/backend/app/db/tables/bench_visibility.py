"""Tables of `bench_visibility` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


bench_visibility_events = doc_table(
    "bench_visibility_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_bench_visibility_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

bench_visibility_records = doc_table(
    "bench_visibility_records",
    Column("created_at", When),
    Column("employee_id", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_bench_visibility_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_bench_visibility_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
    Index("ix_bench_visibility_records_tenant_id_project_key", 'tenant_id', 'project_key'),
    Index("ix_bench_visibility_records_tenant_id_employee_id", 'tenant_id', 'employee_id'),
)
