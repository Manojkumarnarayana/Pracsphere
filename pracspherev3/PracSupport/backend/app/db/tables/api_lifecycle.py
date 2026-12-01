"""Tables of `api_lifecycle` (REVIEWED 2026-10-30, phase 4).

- `api_changelog_entries` (tenant): columns created_at, run_id, sequence; unique per tenant (run_id, sequence). Everything else the module stores is kept in `data`.
- `api_changelog_runs` (tenant): columns baseline_snapshot_id, created_at, created_by, entry_count, title. Everything else the module stores is kept in `data`.
- `api_schema_snapshots` (tenant): columns created_at, created_by. Everything else the module stores is kept in `data`.
- `api_sunset_events` (tenant): columns action, created_at. Everything else the module stores is kept in `data`.
- `sdk_upgrade_guides` (tenant): columns created_at, created_by, updated_at. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


api_changelog_entries = doc_table(
    "api_changelog_entries",
    Column("created_at", When),
    Column("run_id", Str),
    Column("sequence", Int),
    Index("ux_api_changelog_entries_tenant_id_run_id_sequence", 'tenant_id', 'run_id', 'sequence', unique=True),
)

api_changelog_runs = doc_table(
    "api_changelog_runs",
    Column("baseline_snapshot_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("entry_count", Int),
    Column("title", Str),
    Index("ix_api_changelog_runs_tenant_id_created_at", 'tenant_id', 'created_at'),
)

api_schema_snapshots = doc_table(
    "api_schema_snapshots",
    Column("created_at", When),
    Column("created_by", Str),
    Column("sha256", Str),
)

api_sunset_events = doc_table(
    "api_sunset_events",
    Column("action", Str),
    Column("created_at", When),
    Index("ix_api_sunset_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)

sdk_upgrade_guides = doc_table(
    "sdk_upgrade_guides",
    Column("created_at", When),
    Column("created_by", Str),
    Column("updated_at", When),
)
