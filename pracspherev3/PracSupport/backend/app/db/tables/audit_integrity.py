"""Tables of `audit_integrity` (REVIEWED 2026-10-30, phase 4).

Hash-chain entries (`sequence` and `entry_hash` unique per tenant; `created_at` is a column because the hash covers it) and WORM export jobs."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


audit_chain_entries = doc_table(
    "audit_chain_entries",
    Column("sequence", Int),
    Column("entry_hash", Str),
    Column("created_at", When),
    Index("ux_audit_chain_entries_tenant_id_sequence", 'tenant_id', 'sequence', unique=True),
    Index("ux_audit_chain_entries_tenant_id_entry_hash", 'tenant_id', 'entry_hash', unique=True),
)

audit_worm_exports = doc_table(
    "audit_worm_exports",
    Column("completed_at", When),
    Column("created_at", When),
    Column("created_by", Str),
    Column("data_path", Str),
    Column("immutable", Bool),
    Column("manifest_path", Str),
    Column("state", Str),
    Column("tenant_key", Str),
    Column("updated_at", When),
    Index("ix_audit_worm_exports_tenant_id_state_created_at", 'tenant_id', 'state', 'created_at'),
)
