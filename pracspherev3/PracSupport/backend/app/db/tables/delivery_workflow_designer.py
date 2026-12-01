"""Tables of `delivery_workflow_designer` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_workflow_designer_events = doc_table(
    "delivery_workflow_designer_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_workflow_designer_events_tenant_id_resourc_3cc75ad5", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_workflow_designer_records = doc_table(
    "delivery_workflow_designer_records",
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
    Index("ux_delivery_workflow_designer_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_workflow_designer_records_tenant_id_projec_3f226685", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_workflow_designer_records_tenant_id_workfl_852adda6", 'tenant_id', 'workflow_key', 'state'),
    Index("ix_delivery_workflow_designer_records_tenant_id_milest_cadc5c31", 'tenant_id', 'milestone_key', 'updated_at'),
    Index("ix_delivery_workflow_designer_records_tenant_id_client_e08fbb40", 'tenant_id', 'client_key', 'due_at'),
    Index("ix_delivery_workflow_designer_records_tenant_id_rule_k_a53ebc71", 'tenant_id', 'rule_key', 'version_key'),
    Index("ix_delivery_workflow_designer_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
