"""Firm masters, client identity documents, and the firm profile.

Revision ID: 0010_masters
Revises: 0007_document_versions

2026-11-08 (no dead ends in Clients / Tasks / Administration). Additive: seven new tables. Practice areas and case
types kept so far as JSON `records` (kinds practice-areas / case-types) are copied into their tables with the same
ids, and the firm is marked as seeded so the defaults are not added a second time. The old records are left in
place (unused) so a downgrade loses nothing; downgrade drops the new tables only.
"""

import json
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0010_masters"
down_revision = "0009_court"
branch_labels = None
depends_on = None


def _master(name: str, *extra: sa.Column, unique: tuple[str, ...] = ("organisation_id", "name")) -> None:
    op.create_table(name,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        *extra,
        sa.UniqueConstraint(*unique, name=f"uq_{name}_{'name_bench' if 'bench' in unique else 'name'}"),
    )
    op.create_index(f"ix_{name}_organisation_id", name, ["organisation_id"])


def upgrade() -> None:
    _master("branches",
            sa.Column("code", sa.String(20), nullable=False), sa.Column("address", sa.Text(), nullable=False),
            sa.Column("city", sa.String(120), nullable=False), sa.Column("state", sa.String(120), nullable=False),
            sa.Column("phone", sa.String(40), nullable=False), sa.Column("email", sa.String(320), nullable=False),
            sa.Column("is_head_office", sa.Boolean(), nullable=False))
    _master("practice_areas", sa.Column("description", sa.Text(), nullable=False))
    _master("courts",
            sa.Column("court_type", sa.String(30), nullable=False), sa.Column("place", sa.String(120), nullable=False),
            sa.Column("bench", sa.String(120), nullable=False), sa.Column("state", sa.String(120), nullable=False),
            unique=("organisation_id", "name", "bench"))
    _master("case_types",
            sa.Column("short_code", sa.String(30), nullable=False), sa.Column("court_type", sa.String(30), nullable=False),
            sa.Column("practice_area_ids", sa.JSON(), nullable=False))
    op.create_table("master_seeds",
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("master", sa.String(40), primary_key=True),
        sa.Column("seeded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table("client_identity_documents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_id", sa.String(36), sa.ForeignKey("records.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doc_type", sa.String(40), nullable=False),
        sa.Column("number_last4", sa.String(4), nullable=False),
        sa.Column("document_id", sa.String(36), sa.ForeignKey("records.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verified_by_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("verified_on", sa.String(10), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_client_identity_documents_organisation_id", "client_identity_documents", ["organisation_id"])
    op.create_index("ix_client_identity_documents_client_id", "client_identity_documents", ["client_id"])
    op.create_table("firm_profiles",
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("pincode", sa.String(10), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("website", sa.String(300), nullable=False),
        sa.Column("advocate_name", sa.String(200), nullable=False),
        sa.Column("enrolment_number", sa.String(60), nullable=False),
        sa.Column("bar_council", sa.String(120), nullable=False),
        sa.Column("enrolment_year", sa.String(4), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_by_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    _copy_reference_records()


def _when(value: object, default: datetime) -> datetime:
    if isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return default
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _copy_reference_records() -> None:
    bind = op.get_bind()
    records = sa.table("records", sa.column("id"), sa.column("organisation_id"), sa.column("kind"), sa.column("parent_id"),
                       sa.column("payload"), sa.column("created_by_user_id"), sa.column("created_at"))
    now = datetime.now(timezone.utc)
    rows = bind.execute(sa.select(records).where(records.c.kind.in_(["practice-areas", "case-types"]),
                                                 records.c.parent_id.is_(None))).mappings().all()
    seen: set[tuple[str, str, str]] = set()
    seeded: set[tuple[str, str]] = set()
    areas, types = [], []
    for row in sorted(rows, key=lambda r: r["kind"] != "practice-areas"):
        payload = row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"] or "{}")
        name = " ".join(str(payload.get("name") or "").split())[:200]
        key = (row["organisation_id"], row["kind"], name.lower())
        if not name or key in seen:
            continue
        seen.add(key)
        seeded.add((row["organisation_id"], row["kind"]))
        base = {"id": row["id"], "organisation_id": row["organisation_id"], "name": name,
                "active": bool(payload.get("active", True)), "version": 1, "created_by_user_id": row["created_by_user_id"],
                "created_at": _when(row["created_at"], now), "updated_at": now}
        if row["kind"] == "practice-areas":
            areas.append({**base, "description": str(payload.get("description") or "")})
        else:
            types.append({**base, "short_code": str(payload.get("short_code") or "")[:30], "court_type": "",
                          "practice_area_ids": list(payload.get("practice_area_ids") or [])})
    meta = sa.MetaData()
    if areas:
        bind.execute(sa.Table("practice_areas", meta, autoload_with=bind).insert(), areas)
    if types:
        bind.execute(sa.Table("case_types", meta, autoload_with=bind).insert(), types)
    if seeded:
        bind.execute(sa.Table("master_seeds", meta, autoload_with=bind).insert(),
                     [{"organisation_id": org, "master": kind, "seeded_at": now} for org, kind in sorted(seeded)])


def downgrade() -> None:
    op.drop_table("firm_profiles")
    op.drop_index("ix_client_identity_documents_client_id", table_name="client_identity_documents")
    op.drop_index("ix_client_identity_documents_organisation_id", table_name="client_identity_documents")
    op.drop_table("client_identity_documents")
    op.drop_table("master_seeds")
    for name in ("case_types", "courts", "practice_areas", "branches"):
        op.drop_index(f"ix_{name}_organisation_id", table_name=name)
        op.drop_table(name)
