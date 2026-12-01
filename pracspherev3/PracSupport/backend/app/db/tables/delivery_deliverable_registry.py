"""Tables of `delivery_deliverable_registry` (REVIEWED 2026-10-30, phase 4).

- `delivery_deliverable_events` (tenant): columns created_at. Everything else the module stores is kept in `data`.
- `delivery_deliverable_records` (tenant): columns created_at, key, metadata, name, state, updated_at; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_deliverable_events = doc_table(
    "delivery_deliverable_events",
    Column("created_at", When),
    Index("ix_delivery_deliverable_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

delivery_deliverable_records = doc_table(
    "delivery_deliverable_records",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_deliverable_records_tenant_id_key", 'tenant_id', 'key', unique=True),
)
