"""Tables of `delivery_closure_checklists` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_closure_checklists_events = doc_table(
    "delivery_closure_checklists_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_closure_checklists_events_tenant_id_resour_2c754809", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_closure_checklists_records = doc_table(
    "delivery_closure_checklists_records",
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
    Index("ux_delivery_closure_checklists_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_closure_checklists_records_tenant_id_proje_9f492b04", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_closure_checklists_records_tenant_id_progr_8e4a744d", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_closure_checklists_records_tenant_id_portf_e764510a", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_closure_checklists_records_tenant_id_clien_f7edc2ea", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_closure_checklists_records_tenant_id_rag_s_94be6287", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_closure_checklists_records_tenant_id_observed_at", 'tenant_id', 'observed_at'),
)
