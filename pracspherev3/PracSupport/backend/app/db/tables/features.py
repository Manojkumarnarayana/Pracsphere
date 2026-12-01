"""Tables of `features` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `agile_features_events`, `agile_features_records`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


agile_features_events = doc_table(
    "agile_features_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_agile_features_events_tenant_id_resource_key_created_at", 'tenant_id', 'resource_key', 'created_at'),
)

agile_features_records = doc_table(
    "agile_features_records",
    Column("name", Str),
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
    Index("ux_agile_features_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_agile_features_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_agile_features_records_tenant_id_epic_key_state", 'tenant_id', 'epic_key', 'state'),
    Index("ix_agile_features_records_tenant_id_feature_key_state", 'tenant_id', 'feature_key', 'state'),
    Index("ix_agile_features_records_tenant_id_sprint_key_updated_at", 'tenant_id', 'sprint_key', 'updated_at'),
    Index("ix_agile_features_records_tenant_id_team_key_updated_at", 'tenant_id', 'team_key', 'updated_at'),
    Index("ix_agile_features_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
