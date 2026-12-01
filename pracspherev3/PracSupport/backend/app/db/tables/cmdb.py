"""Tables of `cmdb` (REVIEWED 2026-10-30, phase 4).

CI relationships (tenant table, unique per source, target and type). The configuration items themselves live in `problem_mi`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


ci_relationships = doc_table(
    "ci_relationships",
    Column("created_at", When),
    Column("relationship_type", Str),
    Column("source_key", Str),
    Column("target_key", Str),
    Index("ux_ci_relationships_tenant_id_source_key_target_key_re_d5c270d3", 'tenant_id', 'source_key', 'target_key', 'relationship_type', unique=True),
)
