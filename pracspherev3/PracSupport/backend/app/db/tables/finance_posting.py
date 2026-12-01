"""Tables of `finance_posting` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


finance_posting_events = doc_table(
    "finance_posting_events",
    Column("created_at", When),
    Column("created_by", Str),
    Column("credit_note_id", Str),
    Column("event_type", Str),
    Column("invoice_id", Str),
    Column("posted_invoice_id", Str),
    Index("ix_finance_posting_events_tenant_id_event_type_created_at", 'tenant_id', 'event_type', 'created_at'),
)

tax_jurisdiction_rules = doc_table(
    "tax_jurisdiction_rules",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_tax_jurisdiction_rules_tenant_id_key", 'tenant_id', 'key', unique=True),
)
