"""gap1 P3-01 (PracNGO): seed the NGO statutory rules into the compliance engine (data only, no schema change)

Inserts the rule versions in app/compliance_seed_p301_ngo.json (10BD, 10BE, Form 10, 9A, 10B/10BB, ITR-7, FC-4, FCRA
quarterly disclosure; owning app pracngo) as published and UNVERIFIED, skipping any (code, version) already present. The seed
file is separate from compliance_seed.json so parallel P3 batches do not edit the same file. Downgrade deletes only those
versions while they are still unverified and unchanged from the seed (a professional's verification is never removed).

Revision ID: 0009_p301_ngo_rules
Revises: 0008_p303_trade_rules (main's single head at the merge)
Create Date: 2026-11-04
"""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0009_p301_ngo_rules'
down_revision: Union[str, Sequence[str], None] = '0008_p303_trade_rules'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SEED = Path(__file__).resolve().parents[2] / "app" / "compliance_seed_p301_ngo.json"
ACTOR = "seed (gap1 P3-01)"


def _rules() -> list[dict]:
    return json.loads(SEED.read_text(encoding="utf-8"))["rules"]


def upgrade() -> None:
    bind = op.get_bind()
    have = {(c, v) for c, v in bind.execute(sa.text("SELECT code, version FROM compliance_rules")).all()}
    rules = sa.table("compliance_rules", sa.column("id", sa.Uuid()), sa.column("effective_from", sa.Date()),
                     sa.column("effective_to", sa.Date()), sa.column("published_at", sa.DateTime(timezone=True)),
                     sa.column("created_at", sa.DateTime(timezone=True)), sa.column("updated_at", sa.DateTime(timezone=True)),
                     *[sa.column(c) for c in (
                         "code", "version", "title", "act", "form", "authority", "owning_app", "frequency", "citation", "source_url",
                         "state", "verification", "verified_by", "verification_note", "verification_recorded_by", "change_note",
                         "created_by", "published_by")], sa.column("due_rule", sa.JSON()), sa.column("applicability", sa.JSON()))
    now = datetime.now(timezone.utc)
    rows = []
    for r in _rules():
        if (r["code"], r["version"]) in have:
            continue
        rows.append({"id": uuid.uuid4(), "code": r["code"], "version": r["version"], "title": r["title"], "act": r["act"],
                     "form": r.get("form", ""), "authority": r.get("authority", ""), "owning_app": r.get("owning_app", ""),
                     "frequency": r["frequency"], "due_rule": r["due_rule"], "applicability": r.get("applicability", {}),
                     "citation": r["citation"], "source_url": r.get("source_url", ""),
                     "effective_from": date.fromisoformat(r["effective_from"]),
                     "effective_to": date.fromisoformat(r["effective_to"]) if r.get("effective_to") else None,
                     "state": "published", "verification": "unverified", "verified_by": "", "verification_note": "",
                     "verification_recorded_by": "", "change_note": r.get("change_note", ""), "created_by": ACTOR,
                     "published_by": ACTOR, "published_at": now, "created_at": now, "updated_at": now})
    if rows:
        op.bulk_insert(rules, rows)


def downgrade() -> None:
    bind = op.get_bind()
    for r in _rules():
        bind.execute(sa.text("DELETE FROM compliance_rules WHERE code = :c AND version = :v AND created_by = :a "
                             "AND verification = 'unverified'"), {"c": r["code"], "v": r["version"], "a": ACTOR})
