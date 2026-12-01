"""Tables of `legal_discovery` (REVIEWED 2026-10-30, phase 4).

- `legal_preservation_snapshots` (tenant): columns collection_name, hold_id. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


legal_preservation_snapshots = doc_table(
    "legal_preservation_snapshots",
    Column("collection_name", Str),
    Column("hold_id", Str),
    Index("ix_legal_preservation_snapshots_tenant_id_hold_id_coll_2c99d944", 'tenant_id', 'hold_id', 'collection_name'),
)
