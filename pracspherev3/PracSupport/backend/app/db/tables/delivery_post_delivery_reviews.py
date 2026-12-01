"""Tables of `delivery_post_delivery_reviews` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_post_delivery_reviews_events = doc_table(
    "delivery_post_delivery_reviews_events",
    Column("created_at", When),
    Column("human_decision", Bool),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_post_delivery_reviews_events_tenant_id_res_312ba8ca", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_post_delivery_reviews_records = doc_table(
    "delivery_post_delivery_reviews_records",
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
    Index("ux_delivery_post_delivery_reviews_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_pr_c0834fb0", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_pr_da13f155", 'tenant_id', 'program_key', 'state'),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_po_a7310bfa", 'tenant_id', 'portfolio_key', 'state'),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_cl_2737fb2c", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_ra_79b50bfb", 'tenant_id', 'rag_status', 'updated_at'),
    Index("ix_delivery_post_delivery_reviews_records_tenant_id_observed_at", 'tenant_id', 'observed_at'),
)
