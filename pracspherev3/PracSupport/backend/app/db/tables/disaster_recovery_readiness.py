"""Tables of `disaster_recovery_readiness` (REVIEWED 2026-10-30, phase 4).

Generated governance module (install_record_crud): a profile list keyed by `key`, plus an append-only event log.
Both are tenant tables (install_record_crud adds them to TENANT_SCOPED_COLLECTIONS).
- `disaster_recovery_readiness_profiles`: `key` unique per tenant; `name`, `state`, `created_at` / `updated_at` and the editor ids are columns
  (listed, sorted, updated); `metadata` is the free-form object the caller sends.
- `disaster_recovery_readiness_events`: one row per decision (`resource_key`, `decision`, `created_at`); the previous/next state and reason stay in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Json, Str, When, doc_table


disaster_recovery_readiness_profiles = doc_table(
    "disaster_recovery_readiness_profiles",
    Column("key", Str, nullable=False),
    Column("name", Str),
    Column("state", Str),
    Column("metadata", Json),
    Column("created_by", Str),
    Column("updated_by", Str),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_disaster_recovery_readiness_profiles_tenant_id_key", "tenant_id", "key", unique=True),
)

disaster_recovery_readiness_events = doc_table(
    "disaster_recovery_readiness_events",
    Column("resource_key", Str),
    Column("decision", Str),
    Column("created_at", When),
    Index("ix_disaster_recovery_readiness_events_tenant_id_created_at", "tenant_id", "created_at"),
)
