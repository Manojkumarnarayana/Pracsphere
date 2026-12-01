"""Tables of `access_governance` (REVIEWED 2026-10-30, phase 4).

- `abac_policies` (tenant): columns active, key, priority; unique per tenant (key). Everything else the module stores is kept in `data`.
- `delegated_admin_grants` (tenant): columns active, created_at, user_id. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


abac_policies = doc_table(
    "abac_policies",
    Column("active", Bool),
    Column("key", Str),
    Column("priority", Int),
    Index("ux_abac_policies_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_abac_policies_tenant_id_active_priority", 'tenant_id', 'active', 'priority'),
)

delegated_admin_grants = doc_table(
    "delegated_admin_grants",
    Column("active", Bool),
    Column("created_at", When),
    Column("user_id", Str),
    Index("ix_delegated_admin_grants_tenant_id_user_id_active", 'tenant_id', 'user_id', 'active'),
)
