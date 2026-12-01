"""Tables of `customer_impact_validation` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


customer_impact_validation_events = doc_table(
    "customer_impact_validation_events",
    Column("created_at", When),
    Index("ix_customer_impact_validation_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

customer_impact_validation_profiles = doc_table(
    "customer_impact_validation_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_customer_impact_validation_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)
