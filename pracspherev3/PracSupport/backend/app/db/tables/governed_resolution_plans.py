"""Tables of `governed_resolution_plans` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


governed_resolution_approvals = doc_table(
    "governed_resolution_approvals",
    Column("created_at", When),
    Column("decided_at", When),
    Column("decided_by", Str),
    Column("plan_id", Str),
    Column("requested_by", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_governed_resolution_approvals_tenant_id_plan_id_state", 'tenant_id', 'plan_id', 'state'),
)

governed_resolution_feedback = doc_table(
    "governed_resolution_feedback",
    Column("created_at", When),
    Column("created_by", Str),
    Column("plan_id", Str),
)
