"""Tables of `observability_receiver` (REVIEWED 2026-10-30, phase 4): columns for every field the code filters, sorts,
uniquely keys or updates on its own, the rest in `data`; unique/lookup indexes match the lookups the services make."""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


observability_receiver_events = doc_table(
    "observability_receiver_events",
    Column("created_at", When),
    Column("created_by", Str),
    Column("profile_key", Str),
    Column("service_key", Str),
    Column("signature_verified", Bool),
    Index("ix_observability_receiver_events_tenant_id_profile_key_fcedb255", 'tenant_id', 'profile_key', 'created_at'),
)

observability_receiver_profiles = doc_table(
    "observability_receiver_profiles",
    Column("active", Bool),
    Column("created_at", When),
    Column("created_by", Str),
    Column("key", Str),
    Column("name", Str),
    Column("secret_env_var", Str),
    Column("source", Str),
    Column("updated_at", When),
    Column("updated_by", Str),
    Index("ux_observability_receiver_profiles_tenant_id_key", 'tenant_id', 'key', unique=True),
)

observability_signature_failures = doc_table(
    "observability_signature_failures",
    Column("created_at", When),
    Column("profile_key", Str),
    Column("service_key", Str),
    Index("ix_observability_signature_failures_tenant_id_created_at", 'tenant_id', 'created_at'),
)
