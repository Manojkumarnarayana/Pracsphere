"""Tables of `customer_intervention_effectiveness` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `customer_intervention_effectiveness_models`, `customer_intervention_effectiveness_snapshots`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


customer_intervention_effectiveness_models = doc_table(
    "customer_intervention_effectiveness_models",
    Column("created_at", When),
    Column("key", Str),
    Column("metadata", Json),
    Column("name", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_customer_intervention_effectiveness_models_tenant_id_key", 'tenant_id', 'key', unique=True),
)

customer_intervention_effectiveness_snapshots = doc_table(
    "customer_intervention_effectiveness_snapshots",
    Column("created_at", When),
    Index("ix_customer_intervention_effectiveness_snapshots_tenan_e6cacc17", 'tenant_id', 'created_at'),
)
