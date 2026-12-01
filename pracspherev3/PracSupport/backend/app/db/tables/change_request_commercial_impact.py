"""Tables of `change_request_commercial_impact` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


change_request_commercial_impact_events = doc_table(
    "change_request_commercial_impact_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_change_request_commercial_impact_events_tenant_id_r_c376eb0d", 'tenant_id', 'resource_key', 'created_at'),
)

change_request_commercial_impact_records = doc_table(
    "change_request_commercial_impact_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("last_synced_at", When),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Column("source_system", Str),
    Index("ux_change_request_commercial_impact_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_change_request_commercial_impact_records_tenant_id__b150a679", 'tenant_id', 'project_key', 'state'),
    Index("ix_change_request_commercial_impact_records_tenant_id__da32a7fc", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_change_request_commercial_impact_records_tenant_id__a6d1855f", 'tenant_id', 'due_at', 'state'),
)
