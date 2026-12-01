"""Tables of `decisions` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


decisions_events = doc_table(
    "decisions_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_decisions_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

decisions_records = doc_table(
    "decisions_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("severity", Str),
    Column("source_project_key", Str),
    Column("state", Str),
    Column("target_project_key", Str),
    Column("updated_at", When),
    Index("ux_decisions_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_decisions_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_decisions_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_decisions_records_tenant_id_severity_updated_at", 'tenant_id', 'severity', 'updated_at'),
    Index("ix_decisions_records_tenant_id_source_project_key_targ_9e9980e5", 'tenant_id', 'source_project_key', 'target_project_key'),
)
