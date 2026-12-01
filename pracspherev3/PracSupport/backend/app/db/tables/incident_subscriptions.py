"""Tables of `incident_subscriptions` (REVIEWED 2026-10-30, phase 4).

Columns for every field the code filters, sorts, counts, joins or updates on its own (and the unique keys); nested and free-form parts stay in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


major_incident_subscriptions = doc_table(
    "major_incident_subscriptions",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("service_keys", Json),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_major_incident_subscriptions_tenant_id_customer_key", 'tenant_id', 'customer_key', unique=True),
)
