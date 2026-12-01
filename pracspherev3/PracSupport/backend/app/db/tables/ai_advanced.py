"""Tables of `ai_advanced` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


ai_action_plans = doc_table(
    "ai_action_plans",
    Column("approval", Json),
    Column("completed_at", When),
    Column("created_at", When),
    Column("number", Str),
    Column("state", Str),
    Column("steps", Json),
    Column("updated_at", When),
    Index("ux_ai_action_plans_tenant_id_number", 'tenant_id', 'number', unique=True),
    Index("ix_ai_action_plans_state_created_at", 'state', 'created_at'),
)

ai_advanced_counters = doc_table(
    "ai_advanced_counters",
    Column("key", Str),
    Column("sequence", Int),
    Index("ux_ai_advanced_counters_key", 'key', unique=True),
    tenant=False,
)

ai_budget_usage = doc_table(
    "ai_budget_usage",
    Column("actor_id", Str),
    Column("created_at", When),
    Column("estimated_tokens", Float),
    Column("model_key", Str),
    Column("policy_key", Str),
    Column("run_number", Str),
    Index("ix_ai_budget_usage_policy_key_created_at", "tenant_id", 'policy_key', 'created_at'),
)

ai_feedback = doc_table(
    "ai_feedback",
    Column("created_at", When),
    Column("run_number", Str),
    Index("ix_ai_feedback_run_number_created_at", 'run_number', 'created_at'),
)

ai_knowledge_drafts = doc_table(
    "ai_knowledge_drafts",
    Column("ai_run_number", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("draft_type", Str),
    Column("number", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_ai_knowledge_drafts_tenant_id_number", 'tenant_id', 'number', unique=True),
)

ai_memory_items = doc_table(
    "ai_memory_items",
    Column("active", Bool),
    Column("importance", Int),
    Column("organization_id", Str),
    Column("scope_type", Str),
    Column("updated_at", When),
    Column("user_id", Str),
    Index("ix_ai_memory_items_scope_type_user_id_organization_id_active", 'scope_type', 'user_id', 'organization_id', 'active'),
)

ai_models = doc_table(
    "ai_models",
    Column("active", Bool),
    Column("created_at", When),
    Column("key", Str),
    Column("name", Str),
    Index("ux_ai_models_key", "tenant_id", 'key', unique=True),
)

ai_pir_drafts = doc_table(
    "ai_pir_drafts",
    Column("ai_run_number", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("number", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_ai_pir_drafts_tenant_id_number", 'tenant_id', 'number', unique=True),
)

ai_rag_chunks = doc_table(
    "ai_rag_chunks",
    Column("chunk_key", Str),
    Column("created_at", When),
    Column("source", Str),
    Column("source_id", Str),
    Column("source_key", Str),
    Column("title", Str),
    Column("updated_at", When),
    Index("ux_ai_rag_chunks_tenant_id_chunk_key", 'tenant_id', 'chunk_key', unique=True),
    Index("ix_ai_rag_chunks_source_source_key", 'source', 'source_key'),
)

ai_routing_policies = doc_table(
    "ai_routing_policies",
    Column("active", Bool),
    Column("key", Str),
    Column("priority", Int),
    Index("ux_ai_routing_policies_key", "tenant_id", 'key', unique=True),
)

ai_runs = doc_table(
    "ai_runs",
    Column("started_at", When),
    Column("completed_at", When),
    Column("status", Str),
    Column("created_at", When),
    Column("model_key", Str),
    Column("number", Str),
    Index("ux_ai_runs_tenant_id_number", 'tenant_id', 'number', unique=True),
)

ai_tool_definitions = doc_table(
    "ai_tool_definitions",
    Column("active", Bool),
    Column("key", Str),
    Column("name", Str),
    Index("ux_ai_tool_definitions_key", "tenant_id", 'key', unique=True),
)

ai_vector_chunks = doc_table(
    "ai_vector_chunks",
    Column("chunk_key", Str),
    Column("created_at", When),
    Column("source", Str),
    Column("source_key", Str),
    Column("title", Str),
    Column("updated_at", When),
    Index("ux_ai_vector_chunks_tenant_id_chunk_key", 'tenant_id', 'chunk_key', unique=True),
    Index("ix_ai_vector_chunks_source_source_key", 'source', 'source_key'),
)

platform_events = doc_table(
    "platform_events",
    Column("actor_id", Str),
    Column("created_at", When),
    Column("entity_id", Str),
    Column("entity_type", Str),
    Column("event_name", Str),
    Column("event_type", Str),
    Column("observed_at", When),
    Column("occurred_at", When),
    Column("payload", Json),
    Column("source", Str),
    Column("source_module", Str),
    Index("ix_platform_events_tenant_id_event_type_occurred_at", 'tenant_id', 'event_type', 'occurred_at'),
    Index("ix_platform_events_tenant_id_created_at", 'tenant_id', 'created_at'),
)
