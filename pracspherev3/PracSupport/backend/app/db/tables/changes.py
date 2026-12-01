"""Tables of `changes` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `cab_sessions`, `change_freeze_windows`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


cab_sessions = doc_table(
    "cab_sessions",
    Column("end_at", When),
    Column("start_at", When),
    Index("ix_cab_sessions_tenant_id_start_at_end_at", 'tenant_id', 'start_at', 'end_at'),
)

change_freeze_windows = doc_table(
    "change_freeze_windows",
    Column("active", Bool),
    Column("end_at", When),
    Column("start_at", When),
    Index("ix_change_freeze_windows_tenant_id_active_start_at_end_at", 'tenant_id', 'active', 'start_at', 'end_at'),
)
