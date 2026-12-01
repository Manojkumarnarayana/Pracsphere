"""Tables of `major_customer_incidents` (REVIEWED 2026-10-30, phase 4).

- `major_customer_incident_events` (tenant): columns actor_id, created_at, event_type, major_incident_id, note, status. Everything else the module stores is kept in `data`.
- `major_customer_incident_rooms` (tenant): columns created_at, created_by, major_incident_id, room_key, state; unique per tenant (major_incident_id). Everything else the module stores is kept in `data`.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


major_customer_incident_events = doc_table(
    "major_customer_incident_events",
    Column("actor_id", Str),
    Column("created_at", When),
    Column("event_type", Str),
    Column("major_incident_id", Str),
    Column("note", Str),
    Column("status", Str),
)

major_customer_incident_rooms = doc_table(
    "major_customer_incident_rooms",
    Column("created_at", When),
    Column("created_by", Str),
    Column("major_incident_id", Str),
    Column("room_key", Str),
    Column("state", Str),
    Index("ux_major_customer_incident_rooms_tenant_id_major_incident_id", 'tenant_id', 'major_incident_id', unique=True),
)
