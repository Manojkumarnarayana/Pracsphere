"""Tables of `dlp_redaction_review` (REVIEWED 2026-10-30, phase 4).

- `dlp_redaction_approvals` (tenant): columns automatic_redaction_run_id, created_at, created_by, recording_id, review_id. Everything else the module stores is kept in `data`.
- `dlp_redaction_reviews` (tenant): columns automatic_redaction_run_id, created_at, created_by, decided_at, decided_by, state, updated_at. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


dlp_redaction_approvals = doc_table(
    "dlp_redaction_approvals",
    Column("automatic_redaction_run_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("recording_id", Str),
    Column("review_id", Str),
    Index("ix_dlp_redaction_approvals_tenant_id_review_id_created_at", 'tenant_id', 'review_id', 'created_at'),
)

dlp_redaction_reviews = doc_table(
    "dlp_redaction_reviews",
    Column("automatic_redaction_run_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("decided_at", When),
    Column("decided_by", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_dlp_redaction_reviews_tenant_id_state_created_at", 'tenant_id', 'state', 'created_at'),
)
