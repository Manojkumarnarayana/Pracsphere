"""Tables of `milestone_automation_policies` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_milestone_automation_policies_events = doc_table(
    "delivery_milestone_automation_policies_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_milestone_automation_policies_events_tenan_4832a672", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_milestone_automation_policies_records = doc_table(
    "delivery_milestone_automation_policies_records",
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
    Index("ux_delivery_milestone_automation_policies_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_milestone_automation_policies_records_tena_eac89d64", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_milestone_automation_policies_records_tena_b02b5a5f", 'tenant_id', 'workflow_key', 'state'),
    Index("ix_delivery_milestone_automation_policies_records_tena_688af75a", 'tenant_id', 'milestone_key', 'updated_at'),
    Index("ix_delivery_milestone_automation_policies_records_tena_a41f281a", 'tenant_id', 'client_key', 'due_at'),
    Index("ix_delivery_milestone_automation_policies_records_tena_13f018e5", 'tenant_id', 'rule_key', 'version_key'),
    Index("ix_delivery_milestone_automation_policies_records_tena_eda7e0d6", 'tenant_id', 'due_at', 'state'),
)
