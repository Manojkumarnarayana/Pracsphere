"""Tables of `cycle_time` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


agile_cycle_time_events = doc_table(
    "agile_cycle_time_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_agile_cycle_time_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

agile_cycle_time_records = doc_table(
    "agile_cycle_time_records",
    Column("created_at", When),
    Column("due_at", When),
    Column("epic_key", Str),
    Column("feature_key", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("sprint_key", Str),
    Column("state", Str),
    Column("team_key", Str),
    Column("updated_at", When),
    Index("ux_agile_cycle_time_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_agile_cycle_time_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_agile_cycle_time_records_tenant_id_epic_key_state", 'tenant_id', 'epic_key', 'state'),
    Index("ix_agile_cycle_time_records_tenant_id_feature_key_state", 'tenant_id', 'feature_key', 'state'),
    Index("ix_agile_cycle_time_records_tenant_id_sprint_key_updated_at", 'tenant_id', 'sprint_key', 'updated_at'),
    Index("ix_agile_cycle_time_records_tenant_id_team_key_updated_at", 'tenant_id', 'team_key', 'updated_at'),
    Index("ix_agile_cycle_time_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
