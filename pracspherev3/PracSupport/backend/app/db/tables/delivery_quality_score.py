"""Tables of `delivery_quality_score` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


delivery_quality_score_events = doc_table(
    "delivery_quality_score_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_delivery_quality_score_events_tenant_id_resource_ke_b710bf33", 'tenant_id', 'resource_key', 'created_at'),
)

delivery_quality_score_records = doc_table(
    "delivery_quality_score_records",
    Column("client_key", Str),
    Column("created_at", When),
    Column("deliverable_key", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("severity", Str),
    Column("state", Str),
    Column("updated_at", When),
    Index("ux_delivery_quality_score_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_delivery_quality_score_records_tenant_id_project_key_state", 'tenant_id', 'project_key', 'state'),
    Index("ix_delivery_quality_score_records_tenant_id_client_key_eed6bc12", 'tenant_id', 'client_key', 'updated_at'),
    Index("ix_delivery_quality_score_records_tenant_id_deliverabl_e84e9b09", 'tenant_id', 'deliverable_key', 'updated_at'),
    Index("ix_delivery_quality_score_records_tenant_id_severity_updated_at", 'tenant_id', 'severity', 'updated_at'),
)
