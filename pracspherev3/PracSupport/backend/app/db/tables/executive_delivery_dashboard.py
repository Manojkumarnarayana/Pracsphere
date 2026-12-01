"""Tables of `executive_delivery_dashboard` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


executive_delivery_dashboard_profiles = doc_table(
    "executive_delivery_dashboard_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_executive_delivery_dashboard_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)

executive_delivery_dashboard_snapshots = doc_table(
    "executive_delivery_dashboard_snapshots",
    Column("created_at", When),
    Index("ix_executive_delivery_dashboard_snapshots_tenant_id_created_at", 'tenant_id', 'created_at'),
)
