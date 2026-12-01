"""Tables of `billing_milestones` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


billing_milestones_events = doc_table(
    "billing_milestones_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_billing_milestones_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

billing_milestones_records = doc_table(
    "billing_milestones_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("last_synced_at", When),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Column("source_system", Str),
    Index("ux_billing_milestones_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_billing_milestones_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_billing_milestones_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_billing_milestones_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
    Index("ix_billing_milestones_records_tenant_id_source_system__47511ba7", 'tenant_id', 'source_system', 'last_synced_at'),
)
