"""Tables of `executive_delivery_execution` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


executive_delivery_execution_profiles = doc_table(
    "executive_delivery_execution_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_executive_delivery_execution_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)

executive_delivery_execution_snapshots = doc_table(
    "executive_delivery_execution_snapshots",
    Column("created_at", When),
    Index("ix_executive_delivery_execution_snapshots_tenant_id_created_at", 'tenant_id', 'created_at'),
)
