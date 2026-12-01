"""Tables of `delivery_commercial_dashboard` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `delivery_commercial_dashboard_events`, `delivery_commercial_dashboard_records`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_commercial_dashboard_events = doc_table(
    "delivery_commercial_dashboard_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_commercial_dashboard_events_tenant_id_reso_e6a04076", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_commercial_dashboard_records = doc_table(
    "delivery_commercial_dashboard_records",
    Column("name", Str),
    Column("source_system", Str),
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("last_synced_at", When),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_commercial_dashboard_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_commercial_dashboard_records_tenant_id_pro_ab050b16", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_commercial_dashboard_records_tenant_id_cli_80230319", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_commercial_dashboard_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
