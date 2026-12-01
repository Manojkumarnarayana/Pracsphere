"""Tables of `delivery_program_registry` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `delivery_program_events`, `delivery_program_records`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_program_events = doc_table(
    "delivery_program_events",
    Column("created_at", When),
    Index("ix_delivery_program_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

delivery_program_records = doc_table(
    "delivery_program_records",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_program_records_tenant_id_key", 'tenant_id', 'key', unique=True),
)
