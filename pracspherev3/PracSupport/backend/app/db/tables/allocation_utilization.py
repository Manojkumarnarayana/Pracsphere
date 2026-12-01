"""Tables of `allocation_utilization` (REVIEWED 2026-10-30, phase 4).

- `allocation_utilization_events` (tenant): columns created_at, next_state, previous_state, resource_key. Everything else the module stores is kept in `data`.
- `allocation_utilization_records` (tenant): columns created_at, employee_id, key, project_key, state, updated_at; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


allocation_utilization_events = doc_table(
    "allocation_utilization_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_allocation_utilization_events_tenant_id_resource_ke_664e5081", 'tenant_id', 'resource_key', 'created_at'),
)

allocation_utilization_records = doc_table(
    "allocation_utilization_records",
    Column("created_at", When),
    Column("employee_id", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_allocation_utilization_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_allocation_utilization_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
    Index("ix_allocation_utilization_records_tenant_id_project_key", 'tenant_id', 'project_key'),
    Index("ix_allocation_utilization_records_tenant_id_employee_id", 'tenant_id', 'employee_id'),
)
