"""Tables of `executive_business_reviews` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `executive_business_review_items`, `executive_business_reviews`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


executive_business_review_items = doc_table(
    "executive_business_review_items",
    Column("created_at", When),
    Column("created_by", Str),
    Column("review_id", Str),
    Column("state", Str),
    Index("ix_executive_business_review_items_tenant_id_review_id_48c9673d", 'tenant_id', 'review_id', 'created_at'),
)

executive_business_reviews = doc_table(
    "executive_business_reviews",
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_executive_business_reviews_tenant_id_customer_key_created_at", 'tenant_id', 'customer_key', 'created_at'),
)
