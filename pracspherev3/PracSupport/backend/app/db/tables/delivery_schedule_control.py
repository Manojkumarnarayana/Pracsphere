"""Tables of `delivery_schedule_control` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_schedule_control_profiles = doc_table(
    "delivery_schedule_control_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_schedule_control_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)

delivery_schedule_control_snapshots = doc_table(
    "delivery_schedule_control_snapshots",
    Column("created_at", When),
    Index("ix_delivery_schedule_control_snapshots_tenant_id_created_at", 'tenant_id', 'created_at'),
)
