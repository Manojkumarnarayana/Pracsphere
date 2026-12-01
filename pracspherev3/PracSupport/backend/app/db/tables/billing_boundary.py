"""Tables of `billing_boundary` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


payment_events = doc_table(
    "payment_events",
    Column("created_at", When),
    Column("created_by", Str),
    Column("provider_event_id", Str),
    Column("updated_at", When),
    Index("ux_payment_events_tenant_id_provider_event_id", 'tenant_id', 'provider_event_id', unique=True),
)

payment_intents = doc_table(
    "payment_intents",
    Column("created_at", When),
    Column("created_by", Str),
    Column("invoice_number", Str),
    Column("status", Str),
    Column("updated_at", When),
    Index("ix_payment_intents_tenant_id_invoice_number_created_at", 'tenant_id', 'invoice_number', 'created_at'),
)
