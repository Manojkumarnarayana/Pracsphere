"""Tables of `maintenance_risk_scoring` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


maintenance_risk_assessments = doc_table(
    "maintenance_risk_assessments",
    Column("created_at", When),
    Index("ix_maintenance_risk_assessments_tenant_id_created_at", 'tenant_id', 'created_at'),
)

maintenance_risk_profiles = doc_table(
    "maintenance_risk_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_maintenance_risk_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)
