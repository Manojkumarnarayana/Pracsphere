"""Tables of `ai_action_approval_controls` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `delivery_ai_action_approval_controls_events`, `delivery_ai_action_approval_controls_records`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_ai_action_approval_controls_events = doc_table(
    "delivery_ai_action_approval_controls_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_ai_action_approval_controls_events_tenant__1947ed89", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_ai_action_approval_controls_records = doc_table(
    "delivery_ai_action_approval_controls_records",
    Column("name", Str),
    Column("ai_run_key", Str),
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("milestone_key", Str),
    Column("model_name", Str),
    Column("program_key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_ai_action_approval_controls_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_ai_action_approval_controls_records_tenant_f083eccb", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_ai_action_approval_controls_records_tenant_dc14dac6", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_ai_action_approval_controls_records_tenant_01f144f4", 'tenant_id', 'milestone_key', 'updated_at'),
    Index("ix_delivery_ai_action_approval_controls_records_tenant_95fac672", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_ai_action_approval_controls_records_tenant_719de537", 'tenant_id', 'ai_run_key', 'updated_at'),
)
