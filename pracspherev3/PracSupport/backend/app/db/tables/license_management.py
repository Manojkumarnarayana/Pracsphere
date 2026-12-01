"""Tables of `license_management` (REVIEWED 2026-10-30, phase 4).

Columns and indexes checked against the module's filters, sorts and original create_index calls.
"""
from __future__ import annotations

from sqlalchemy import Column, Index

from app.db.base import Bool, Float, Int, Json, Str, When, doc_table


license_entitlements = doc_table(
    "license_entitlements",
    Column("active", Bool),
    Column("key", Str),
    Column("software_name", Str),
    Column("software_name_normalized", Str),
    Index("ux_license_entitlements_tenant_id_key", 'tenant_id', 'key', unique=True),
    Index("ix_license_entitlements_tenant_id_software_normalized_active", 'tenant_id', 'software_name_normalized', 'active'),
)
