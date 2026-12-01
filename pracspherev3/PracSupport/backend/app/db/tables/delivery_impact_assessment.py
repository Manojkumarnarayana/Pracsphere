"""Tables of `delivery_impact_assessment` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_impact_assessment_events = doc_table(
    "delivery_impact_assessment_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_impact_assessment_events_tenant_id_resourc_d6549a15", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_impact_assessment_records = doc_table(
    "delivery_impact_assessment_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_impact_assessment_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_impact_assessment_records_tenant_id_projec_74e28d0e", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_impact_assessment_records_tenant_id_client_01a6a841", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_impact_assessment_records_tenant_id_state__f0ebfa24", 'tenant_id', 'state', 'updated_at'),
)
