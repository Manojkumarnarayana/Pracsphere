"""Tables of `delivery_knowledge_handovers` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_knowledge_handovers_events = doc_table(
    "delivery_knowledge_handovers_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_knowledge_handovers_events_tenant_id_resou_bcd9b24b", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_knowledge_handovers_records = doc_table(
    "delivery_knowledge_handovers_records",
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
    Index("ux_delivery_knowledge_handovers_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_proj_dad91e4b", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_prog_3ff5ed4b", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_port_616f31c3", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_clie_d4e75d49", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_rag__dfbdfc33", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_knowledge_handovers_records_tenant_id_observed_at", 'tenant_id', 'observed_at'),
)
