"""Tables of `api_sunset_gate` (REVIEWED 2026-10-30, phase 4).

Tenant tables: `api_sunset_gate_blocks`, `api_sunset_gate_checks`, `api_sunset_gate_policies`.
Columns are the fields the module looks up, filters, sorts, counts or updates on its own (keys, ids, state, timestamps, numbers it compares); the free-form payload stays in `data`.
Unique indexes on tenant tables start with `tenant_id`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


api_sunset_gate_blocks = doc_table(
    "api_sunset_gate_blocks",
    Column("campaign_id", Str),
    Column("check_id", Str),
    Column("consumer_key", Str),
    Column("created_at", When),
    Column("policy_key", Str),
    Column("reason", Str),
    Index("ix_api_sunset_gate_blocks_tenant_id_policy_key_created_at", 'tenant_id', 'policy_key', 'created_at'),
)

api_sunset_gate_checks = doc_table(
    "api_sunset_gate_checks",
    Column("active_waiver", Bool),
    Column("campaign_id", Str),
    Column("checked_by", Str),
    Column("consumer_key", Str),
    Column("created_at", When),
    Column("policy_key", Str),
    Index("ix_api_sunset_gate_checks_tenant_id_policy_key_created_at", 'tenant_id', 'policy_key', 'created_at'),
)

api_sunset_gate_policies = doc_table(
    "api_sunset_gate_policies",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("method", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_api_sunset_gate_policies_tenant_id_key", 'tenant_id', 'key', unique=True),
)
