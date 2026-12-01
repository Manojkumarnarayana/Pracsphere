"""Tables of `delivery_forecasting` (REVIEWED 2026-10-30, phase 4).

Records and their state-change events; `key` is unique per tenant, the filtered and sorted fields are columns, everything else is in `data`."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


agile_delivery_forecasting_events = doc_table(
    "agile_delivery_forecasting_events",
    Column("created_at", When),
    Column("next_state", Str),
    Column("previous_state", Str),
    Column("resource_key", Str),
    Index("ix_agile_delivery_forecasting_events_tenant_id_resourc_6304f960", 'tenant_id', 'resource_key', 'created_at'),
)

agile_delivery_forecasting_records = doc_table(
    "agile_delivery_forecasting_records",
    Column("created_at", When),
    Column("due_at", When),
    Column("epic_key", Str),
    Column("feature_key", Str),
    Column("key", Str),
    Column("project_key", Str),
    Column("sprint_key", Str),
    Column("state", Str),
    Column("team_key", Str),
    Column("updated_at", When),
    Index("ux_agile_delivery_forecasting_records_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_agile_delivery_forecasting_records_tenant_id_projec_074eebe0", 'tenant_id', 'project_key', 'state'),
    Index("ix_agile_delivery_forecasting_records_tenant_id_epic_key_state", 'tenant_id', 'epic_key', 'state'),
    Index("ix_agile_delivery_forecasting_records_tenant_id_featur_5841bb0a", 'tenant_id', 'feature_key', 'state'),
    Index("ix_agile_delivery_forecasting_records_tenant_id_sprint_cbcacf29", 'tenant_id', 'sprint_key', 'updated_at'),
    Index("ix_agile_delivery_forecasting_records_tenant_id_team_k_7d398503", 'tenant_id', 'team_key', 'updated_at'),
    Index("ix_agile_delivery_forecasting_records_tenant_id_due_at_state", 'tenant_id', 'due_at', 'state'),
)
