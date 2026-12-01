"""Tables of `ai_governance_compliance` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


ai_governance_compliance_events = doc_table(
    "ai_governance_compliance_events",
    Column("created_at", When),
    Index("ix_ai_governance_compliance_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

ai_governance_compliance_profiles = doc_table(
    "ai_governance_compliance_profiles",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_ai_governance_compliance_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)
