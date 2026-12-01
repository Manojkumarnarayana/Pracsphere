"""Tables of `governed_action_contracts` (REVIEWED 2026-10-30, phase 4).

Columns and indexes checked against the module's filters, sorts and original create_index calls.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


governed_action_dry_runs = doc_table(
    "governed_action_dry_runs",
    Column("contract_key", Str),
    Column("created_at", When),
    Column("created_by", Str),
    Column("execution_request_id", Str),
    Column("state", Str),
    Index("ix_governed_action_dry_runs_tenant_id_execution_reques_b38b4b88", 'tenant_id', 'execution_request_id', 'created_at'),
)

governed_action_rollback_events = doc_table(
    "governed_action_rollback_events",
    Column("contract_key", Str),
    Column("created_at", When),
    Column("execution_request_id", Str),
    Column("requested_by", Str),
    Column("rollback_action_type", Str),
    Column("state", Str),
    Index("ix_governed_action_rollback_events_tenant_id_execution_e7427517", 'tenant_id', 'execution_request_id', 'created_at'),
)
