"""Tables of `delivery_execution_board` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_execution_board_events = doc_table(
    "delivery_execution_board_events",
    Column("created_at", When),
    Index("ix_delivery_execution_board_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

delivery_execution_board_records = doc_table(
    "delivery_execution_board_records",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_execution_board_records_tenant_id_key", 'tenant_id', 'key', unique=True),
)
