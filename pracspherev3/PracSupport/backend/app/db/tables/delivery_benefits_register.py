"""Tables of `delivery_benefits_register` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_benefits_register_events = doc_table(
    "delivery_benefits_register_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_benefits_register_events_tenant_id_resourc_912a4a77", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_benefits_register_records = doc_table(
    "delivery_benefits_register_records",
    Column("requires_human_action", Bool),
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
    Index("ux_delivery_benefits_register_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_benefits_register_records_tenant_id_projec_ee2f8bdd", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_benefits_register_records_tenant_id_progra_e07cc526", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_benefits_register_records_tenant_id_portfo_a7620a75", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_benefits_register_records_tenant_id_client_f49c5fa3", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_benefits_register_records_tenant_id_rag_st_063a4e07", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_benefits_register_records_tenant_id_observed_at", 'tenant_id', 'observed_at'),
    Index("ix_delivery_benefits_register_records_tenant_id_re_e320d14d", 'tenant_id', 'requires_human_action', 'state'),
)
