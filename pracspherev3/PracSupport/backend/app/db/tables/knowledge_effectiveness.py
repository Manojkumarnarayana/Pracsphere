"""Tables of `knowledge_effectiveness` (REVIEWED 2026-10-30, phase 4).

- `knowledge_deflection_events` (tenant): columns article_key, created_at, created_by. Everything else the module stores is kept in `data`.
- `knowledge_effectiveness_snapshots` (tenant): columns article_key, created_at, created_by. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


knowledge_deflection_events = doc_table(
    "knowledge_deflection_events",
    Column("article_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Index("ix_knowledge_deflection_events_tenant_id_article_key_created_at", 'tenant_id', 'article_key', 'created_at'),
)

knowledge_effectiveness_snapshots = doc_table(
    "knowledge_effectiveness_snapshots",
    Column("article_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Index("ix_knowledge_effectiveness_snapshots_tenant_id_created_at", 'tenant_id', 'created_at'),
)
