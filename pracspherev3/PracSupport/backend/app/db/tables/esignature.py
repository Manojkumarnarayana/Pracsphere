"""Tables of `esignature` (REVIEWED 2026-10-30, phase 4).

- `esignature_envelopes` (tenant): columns created_at, created_by, document_path, error, external_id, provider_key, related_type, sent_at, status, title, updated_at, updated_by. Everything else the module stores is kept in `data`.
- `esignature_events` (tenant): columns created_at, created_by, envelope_id, event_type. Everything else the module stores is kept in `data`.
- `esignature_evidence` (tenant): columns created_at, envelope_id, evidence_path. Everything else the module stores is kept in `data`.
- `esignature_providers` (tenant): columns active, created_at, created_by, key, updated_at, updated_by; unique per tenant (key). Everything else the module stores is kept in `data`.
- `esignature_signers` (tenant): columns created_at, email, envelope_id, name, sequence, status; unique per tenant (envelope_id, sequence). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


esignature_envelopes = doc_table(
    "esignature_envelopes",
    Column("created_at", When),
    Column("created_by", Str),
    Column("document_path", Str),
    Column("error", Str),
    Column("external_id", Str),
    Column("provider_key", Str),
    Column("related_type", Str),
    Column("sent_at", When),
    Column("status", Str),
    Column("title", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
)

esignature_events = doc_table(
    "esignature_events",
    Column("created_at", When),
    Column("created_by", Str),
    Column("envelope_id", Str),
    Column("event_type", Str),
    Index("ix_esignature_events_tenant_id_envelope_id_created_at", 'tenant_id', 'envelope_id', 'created_at'),
)

esignature_evidence = doc_table(
    "esignature_evidence",
    Column("created_at", When),
    Column("envelope_id", Str),
    Column("evidence_path", Str),
    Index("ix_esignature_evidence_tenant_id_envelope_id", 'tenant_id', 'envelope_id'),
)

esignature_providers = doc_table(
    "esignature_providers",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_esignature_providers_tenant_id_key", 'tenant_id', 'key', unique=True),
)

esignature_signers = doc_table(
    "esignature_signers",
    Column("created_at", When),
    Column("email", Str),
    Column("envelope_id", Str),
    Column("name", Str),
    Column("sequence", Int),
    Column("status", Str),
    Index("ux_esignature_signers_tenant_id_envelope_id_sequence", 'tenant_id', 'envelope_id', 'sequence', unique=True),
)
