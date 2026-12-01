"""Tables of `channel_security` (REVIEWED 2026-10-30, phase 4).

Columns for every field the code filters, sorts, counts, joins or updates on its own (and the unique keys); nested and free-form parts stay in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


attachment_scan_jobs = doc_table(
    "attachment_scan_jobs",
    Column("attachment_id", Str),
    Column("attempts", Int),
    Column("created_at", When),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_attachment_scan_jobs_tenant_id_state_created_at", 'tenant_id', 'state', 'created_at'),
)

attachment_scan_results = doc_table(
    "attachment_scan_results",
    Column("attachment_id", Str),
    Column("created_at", When),
    Column("engine", Str),
    Column("scanned_at", When),
)

customer_identity_verifications = doc_table(
    "customer_identity_verifications",
    Column("created_at", When),
    Column("created_by", Str),
    Column("decided_at", When),
    Column("decided_by", Str),
    Column("expires_at", When),
    Column("state", Str),
    Column("subject_type", Str),
    Column("subject_value", Str),
    Column("updated_at", When),
    Column("token_hash", Str),
    Index("ix_customer_identity_verifications_tenant_id_subject_t_70fa0265", 'tenant_id', 'subject_type', 'subject_value', 'created_at'),
    Index("ux_customer_identity_verifications_tenant_id_token_hash", 'tenant_id', 'token_hash', unique=True),
)

email_sender_verifications = doc_table(
    "email_sender_verifications",
    Column("created_at", When),
    Column("email", Str),
    Column("updated_at", When),
    Column("verification_id", Str),
    Column("verified", Bool),
    Column("verified_at", When),
    Index("ux_email_sender_verifications_tenant_id_email", 'tenant_id', 'email', unique=True),
)

secure_attachments = doc_table(
    "secure_attachments",
    Column("content_type", Str),
    Column("conversation_id", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("dlp_state", Str),
    Column("file_name", Str),
    Column("malware_scan_state", Str),
    Column("quarantined", Bool),
    Column("record_type", Str),
    Column("scan_state", Str),
    Column("sha256", Str),
    Column("size_bytes", Int),
    Column("stored_path", Str),
    Column("updated_at", When),
    Index("ix_secure_attachments_tenant_id_sha256", 'tenant_id', 'sha256'),
)
