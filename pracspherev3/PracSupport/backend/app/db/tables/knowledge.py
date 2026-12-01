"""Tables of the knowledge base and the governed implementation briefs (REVIEWED 2026-10-30, phase 2).

Knowledge (`modules/knowledge_platform/articles`), all tenant-scoped:
- `knowledge_articles`: `key` is unique per tenant. `status` (published|draft) drives the staff API; `published` is a
  separate flag the portal / agent-assist readers filter on (it was never written by the article API, kept as is).
  `keywords` is a jsonb array searched with an EXISTS over its elements; `body`, `related_keys` (lists),
  `created_by`, `updated_by` and anything else stay in `data`.
- `knowledge_article_votes`: one vote per user per article. The table is tenant-scoped and
  unique on (tenant_id, article_key, user_id).

Implementation briefs (`modules/implementation_briefs`), all tenant-scoped:
- `implementation_briefs`: one per change-request number. Columns are what the router and the concurrency guard
  (`_guarded_update`: number + current_version + active_stage + status) filter and sort on. `stages` and `references`
  (lists of objects with datetimes) and the requester / title text stay in `data`.
- `implementation_brief_versions`: insert-only content versions, unique on (tenant_id, number, version). The body
  (`content`) and `references` stay in `data`.
- `implementation_brief_events`: the workspace feed, newest first per brief.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Int, Json, Str, When, doc_table

knowledge_articles = doc_table(
    "knowledge_articles",
    Column("key", Str, nullable=False),
    Column("title", Str),
    Column("category", Str),
    Column("summary", Str),
    Column("status", Str),
    Column("keywords", Json),
    Column("popular", Bool),
    Column("published", Bool),
    Column("helpful_count", Int),
    Column("not_helpful_count", Int),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_knowledge_articles_tenant_id_key", "tenant_id", "key", unique=True),
    Index("ix_knowledge_articles_status_updated_at", "tenant_id", "status", "updated_at"),
    Index("ix_knowledge_articles_published_updated_at", "tenant_id", "published", "updated_at"),
)

knowledge_article_votes = doc_table(
    "knowledge_article_votes",
    Column("article_key", Str, nullable=False),
    Column("user_id", Str, nullable=False),
    Column("helpful", Bool),
    Column("voted_at", When),
    Index("ux_knowledge_article_votes_tenant_id_article_key_user_id", "tenant_id", "article_key", "user_id",
          unique=True),
)

implementation_briefs = doc_table(
    "implementation_briefs",
    Column("number", Str, nullable=False),
    Column("status", Str),
    Column("active_stage", Str),
    Column("final_decision", Str),
    Column("current_version", Int),
    Column("requester_id", Str),
    Column("work_item_key", Str),
    Column("created_at", When),
    Column("updated_at", When),
    Index("ux_implementation_briefs_tenant_id_number", "tenant_id", "number", unique=True),
    Index("ix_implementation_briefs_stage_updated_at", "tenant_id", "active_stage", "updated_at"),
)

implementation_brief_versions = doc_table(
    "implementation_brief_versions",
    Column("number", Str, nullable=False),
    Column("version", Int, nullable=False),
    Column("role", Str),
    Column("status", Str),
    Column("author_id", Str),
    Column("author_name", Str),
    Column("summary", Str),
    Column("created_at", When),
    Index("ux_implementation_brief_versions_tenant_id_number_version", "tenant_id", "number", "version",
          unique=True),
)

implementation_brief_events = doc_table(
    "implementation_brief_events",
    Column("number", Str, nullable=False),
    Column("kind", Str),
    Column("stage", Str),
    Column("version", Int),
    Column("author_id", Str),
    Column("author_name", Str),
    Column("body", Str),
    Column("created_at", When),
    Index("ix_implementation_brief_events_number_created_at", "tenant_id", "number", "created_at"),
)
