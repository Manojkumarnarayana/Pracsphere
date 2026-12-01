"""Tables of the platform audit log (REVIEWED 2026-10-29, phase 0 pilot).

`audit_logs`: one row per audited action, tenant-scoped. `changes` and `metadata` are free-form (jsonb columns:
the client portal and PracHub sync read `metadata.visibility`, `metadata.body`, `metadata.author_*`).
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Json, Str, When, doc_table

audit_logs = doc_table(
    "audit_logs",
    Column("entity_type", Str),
    Column("entity_id", Str),
    Column("action", Str),
    Column("actor_id", Str),
    Column("changes", Json),
    Column("metadata", Json),
    Column("resource_type", Str),  # operations record tombstones
    Column("resource_key", Str),
    Column("created_at", When, nullable=False),
    Index("ix_audit_logs_entity", "tenant_id", "entity_type", "entity_id", "created_at"),
    Index("ix_audit_logs_type_created", "tenant_id", "entity_type", "created_at"),
    Index("ix_audit_logs_created_at", "created_at"),
)
