"""Tables of `evidence_verification_audit` (REVIEWED 2026-10-30, phase 4).

- `evidence_verification_audit_events` (tenant): columns created_at. Everything else the module stores is kept in `data`.
- `evidence_verification_audit_manifests` (tenant): columns created_at, key, metadata, name, state, updated_at; unique per tenant (key). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


evidence_verification_audit_events = doc_table(
    "evidence_verification_audit_events",
    Column("created_at", When),
    Index("ix_evidence_verification_audit_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

evidence_verification_audit_manifests = doc_table(
    "evidence_verification_audit_manifests",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_evidence_verification_audit_manifests_tenant_id_key", 'tenant_id', 'key', unique=True),
)
