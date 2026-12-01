"""Tables of `meeting_action_items` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


meeting_action_items_events = doc_table(
    "meeting_action_items_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_meeting_action_items_events_tenant_id_resource_key__fceaddc3", 'tenant_id', 'resource_key', 'created_at'),
)

meeting_action_items_records = doc_table(
    "meeting_action_items_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_meeting_action_items_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_meeting_action_items_records_tenant_id_client_key_updated_at", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_meeting_action_items_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_meeting_action_items_records_tenant_id_state_updated_at", 'tenant_id', 'state', 'updated_at'),
)
