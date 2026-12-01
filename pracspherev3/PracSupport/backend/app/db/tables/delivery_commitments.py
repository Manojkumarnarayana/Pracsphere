"""Tables of `delivery_commitments` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_commitments_events = doc_table(
    "delivery_commitments_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_commitments_events_tenant_id_resource_key__9158c634", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_commitments_records = doc_table(
    "delivery_commitments_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("due_at", When),
    Column("key", Str),
    Column("milestone_key", Str),
    Column("project_key", Str),
    Column("rule_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Column("version_key", Str),
    Column("workflow_key", Str),
    Index("ux_delivery_commitments_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_commitments_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_commitments_records_tenant_id_workflow_key_state", 'tenant_id', 'workflow_key', 'state'),
    Index("ix_delivery_commitments_records_tenant_id_milestone_ke_878324d1", 'tenant_id', 'milestone_key', 'updated_at'),
    Index("ix_delivery_commitments_records_tenant_id_client_key_due_at", 'tenant_id', 'client_key', 'due_at'),
    Index("ix_delivery_commitments_records_tenant_id_rule_key_version_key", 'tenant_id', 'rule_key', 'version_key'),
    Index("ix_delivery_commitments_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
