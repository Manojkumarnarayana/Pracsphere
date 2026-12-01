"""Tables of `delivery_effectiveness_score` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `delivery_effectiveness_score_events`, `delivery_effectiveness_score_records`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_effectiveness_score_events = doc_table(
    "delivery_effectiveness_score_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_effectiveness_score_events_tenant_id_resou_72a166a7", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_effectiveness_score_records = doc_table(
    "delivery_effectiveness_score_records",
    Column("name", Str),
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("observed_at", When),
    Column("portfolio_key", Str),
    Column("program_key", Str),
    Column("project_key", Str),
    Column("rag_status", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_effectiveness_score_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_effectiveness_score_records_tenant_id_proj_091ac2d3", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_effectiveness_score_records_tenant_id_prog_d424970b", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_effectiveness_score_records_tenant_id_port_42d9c6f1", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_effectiveness_score_records_tenant_id_clie_1be011e2", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_effectiveness_score_records_tenant_id_rag__74ad50b6", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_effectiveness_score_records_tenant_id_observed_at", 'tenant_id', 'observed_at'),
)
