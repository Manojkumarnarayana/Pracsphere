"""Tables of `knowledge_lifecycle` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `knowledge_article_versions`, `knowledge_duplicate_candidates`, `knowledge_lifecycle_events`, `knowledge_published_articles`, `knowledge_review_schedules`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


knowledge_article_versions = doc_table(
    "knowledge_article_versions",
    Column("article_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("state", Str),
    Column("version_number", Int),
    Index("ux_knowledge_article_versions_tenant_id_article_key_ve_19038f60", 'tenant_id', 'article_key', 'version_number', unique=True),
)

knowledge_duplicate_candidates = doc_table(
    "knowledge_duplicate_candidates",
    Column("created_at", When),
    Column("created_by", Str),
    Index("ix_knowledge_duplicate_candidates_tenant_id_created_at", 'tenant_id', 'created_at'),
)

knowledge_lifecycle_events = doc_table(
    "knowledge_lifecycle_events",
    Column("actor_id", Str),
    Column("article_key", Str),
    Column("created_at", When),
    Column("from_state", Str),
    Column("to_state", Str),
    Column("transition", Str),
    Index("ix_knowledge_lifecycle_events_tenant_id_article_key_created_at", 'tenant_id', 'article_key', 'created_at'),
)

knowledge_published_articles = doc_table(
    "knowledge_published_articles",
    Column("article_key", Str),
    Column("body", Str),
    Column("category", Str),
    Column("created_at", When),
    Column("published_at", When),
    Column("published_by", Str),
    Column("review_id", Str),
    Column("source_id", Str),
    Column("source_type", Str),
    Column("state", Str),
    Column("title", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_knowledge_published_articles_tenant_id_article_key", 'tenant_id', 'article_key', unique=True),
)

knowledge_review_schedules = doc_table(
    "knowledge_review_schedules",
    Column("active", Bool),
    Column("article_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("next_review_at", When),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_knowledge_review_schedules_tenant_id_article_key", 'tenant_id', 'article_key', unique=True),
)
