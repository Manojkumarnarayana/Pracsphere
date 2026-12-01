"""Tables of `delivery_risk_prediction` (REVIEWED 2026-10-30, phase 4).

Phase 4 batch 3. Reviewed against the module code: columns for what is filtered, sorted, counted, unique or updated
on its own, the rest in `data`; indexes for the service lookups (tenant tables lead with
`tenant_id`; token lookups that run before a tenant is known are unique on `token_hash` alone)."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_risk_prediction_events = doc_table(
    "delivery_risk_prediction_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_risk_prediction_events_tenant_id_resource__35c365c4", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_risk_prediction_records = doc_table(
    "delivery_risk_prediction_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("key", Str),
    Column("project_key", Str),
    Column("severity", Str),
    Column("source_project_key", Str),
    Column("state", Str),
    Column("target_project_key", Str),
    Column("updated_at", When),
    Index("ux_delivery_risk_prediction_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_risk_prediction_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_risk_prediction_records_tenant_id_client_k_1a488459", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_risk_prediction_records_tenant_id_severity_cd898272", 'tenant_id', 'severity', 'updated_at'),
    Index("ix_delivery_risk_prediction_records_tenant_id_source_p_04e9f863", 'tenant_id', 'source_project_key', 'target_project_key'),
)
