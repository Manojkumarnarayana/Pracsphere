"""Tables of `dlp_redaction` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


dlp_redaction_jobs = doc_table(
    "dlp_redaction_jobs",
    Column("completed_at", When),
    Column("created_at", When),
    Column("created_by", Str),
    Column("policy_key", Str),
    Column("result_id", Str),
    Column("source_type", Str),
    Column("state", Str),
    Index("ix_dlp_redaction_jobs_tenant_id_created_at", 'tenant_id', 'created_at'),
)

dlp_redaction_policies = doc_table(
    "dlp_redaction_policies",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_dlp_redaction_policies_tenant_id_key", 'tenant_id', 'key', unique=True),
)

dlp_redaction_results = doc_table(
    "dlp_redaction_results",
    Column("created_at", When),
    Column("job_id", Str),
    Column("policy_key", Str),
    Column("source_type", Str),
)
