"""Tables of `customer_outcomes` (REVIEWED 2026-10-30, phase 4).

- `customer_health_explanations` (tenant): columns created_at, created_by, customer_key, health_snapshot_id, trend_delta. Everything else the module stores is kept in `data`.
- `customer_health_fusion_snapshots` (tenant): columns adoption_score, created_at, created_by, customer_key, health_score, profile_key, renewal_risk_score, sentiment_score, support_risk_score. Everything else the module stores is kept in `data`.
- `customer_health_trends` (tenant): columns created_at, customer_key, health_snapshot_id, trend_delta. Everything else the module stores is kept in `data`.
- `customer_milestones` (tenant): columns created_at, created_by, objective_id, state, updated_at. Everything else the module stores is kept in `data`.
- `customer_objectives` (tenant): columns created_at, created_by, customer_key, state, updated_at. Everything else the module stores is kept in `data`.
- `customer_outcome_scores` (tenant): columns created_at, created_by, customer_key, overall_score. Everything else the module stores is kept in `data`.
- `customer_risk_signals` (tenant): columns churn_score, created_at, customer_key, expansion_score, health_snapshot_id, state. Everything else the module stores is kept in `data`.
- `customer_success_action_plans` (tenant): columns created_at, created_by, customer_key, state, updated_at. Everything else the module stores is kept in `data`.
- `ebr_presentation_packs` (tenant): columns created_at, customer_key. Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


customer_health_explanations = doc_table(
    "customer_health_explanations",
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("health_snapshot_id", Str),
    Column("trend_delta", Float),
)

customer_health_fusion_snapshots = doc_table(
    "customer_health_fusion_snapshots",
    Column("adoption_score", Float),
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("health_score", Float),
    Column("profile_key", Str),
    Column("renewal_risk_score", Float),
    Column("sentiment_score", Float),
    Column("support_risk_score", Float),
    Index("ix_customer_health_fusion_snapshots_tenant_id_customer_5340c28d", 'tenant_id', 'customer_key', 'created_at'),
)

customer_health_trends = doc_table(
    "customer_health_trends",
    Column("created_at", When),
    Column("customer_key", Str),
    Column("health_snapshot_id", Str),
    Column("trend_delta", Float),
)

customer_milestones = doc_table(
    "customer_milestones",
    Column("created_at", When),
    Column("created_by", Str),
    Column("objective_id", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_customer_milestones_tenant_id_objective_id_state", 'tenant_id', 'objective_id', 'state'),
)

customer_objectives = doc_table(
    "customer_objectives",
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_customer_objectives_tenant_id_customer_key_state", 'tenant_id', 'customer_key', 'state'),
)

customer_outcome_scores = doc_table(
    "customer_outcome_scores",
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("overall_score", Float),
    Index("ix_customer_outcome_scores_tenant_id_customer_key_created_at", 'tenant_id', 'customer_key', 'created_at'),
)

customer_risk_signals = doc_table(
    "customer_risk_signals",
    Column("churn_score", Float),
    Column("created_at", When),
    Column("customer_key", Str),
    Column("expansion_score", Float),
    Column("health_snapshot_id", Str),
    Column("state", Str),
    Index("ix_customer_risk_signals_tenant_id_customer_key_created_at", 'tenant_id', 'customer_key', 'created_at'),
)

customer_success_action_plans = doc_table(
    "customer_success_action_plans",
    Column("created_at", When),
    Column("created_by", Str),
    Column("customer_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ix_customer_success_action_plans_tenant_id_customer_key_state", 'tenant_id', 'customer_key', 'state'),
)

ebr_presentation_packs = doc_table(
    "ebr_presentation_packs",
    Column("created_at", When),
    Column("customer_key", Str),
)
