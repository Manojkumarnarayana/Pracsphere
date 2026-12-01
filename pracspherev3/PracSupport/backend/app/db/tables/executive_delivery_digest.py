"""Tables of `executive_delivery_digest` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_executive_delivery_digest_events = doc_table(
    "delivery_executive_delivery_digest_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_executive_delivery_digest_events_tenant_id_266be16f", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_executive_delivery_digest_records = doc_table(
    "delivery_executive_delivery_digest_records",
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
    Index("ux_delivery_executive_delivery_digest_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_f6601ae2", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_90ebd179", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_08769331", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_248830e1", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_4472d91c", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_executive_delivery_digest_records_tenant_i_79058c7f", 'tenant_id', 'observed_at'),
)
