"""Writs register: writ petitions, writ appeals and contempt cases (app/models_writs.py).

Revision ID: 0008_writs
Revises: 0007_document_versions

2026-11-08. Additive only: one new table. Downgrade drops it; matters, hearings and drafts linked to writs are untouched
(drafts keep their `variables.writ_id`, which then points nowhere and is ignored).
"""

from alembic import op
import sqlalchemy as sa

revision = "0008_writs"
down_revision = "0007_document_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("writs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(4), nullable=False),
        sa.Column("client_id", sa.String(36), nullable=False),
        sa.Column("matter_id", sa.String(36), nullable=True),
        sa.Column("parent_writ_id", sa.String(36), sa.ForeignKey("writs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("court", sa.String(250), nullable=False),
        sa.Column("bench", sa.String(10), nullable=False),
        sa.Column("writ_types", sa.JSON(), nullable=False),
        sa.Column("sr_number", sa.String(40), nullable=False),
        sa.Column("case_number", sa.String(40), nullable=False),
        sa.Column("case_year", sa.String(4), nullable=False),
        sa.Column("filed_on", sa.Date(), nullable=True),
        sa.Column("registered_on", sa.Date(), nullable=True),
        sa.Column("petitioners", sa.JSON(), nullable=False),
        sa.Column("respondents", sa.JSON(), nullable=False),
        sa.Column("impugned_order", sa.JSON(), nullable=False),
        sa.Column("relief", sa.Text(), nullable=False),
        sa.Column("interim_relief", sa.Text(), nullable=False),
        sa.Column("interim_order", sa.JSON(), nullable=False),
        sa.Column("notice_ordered_on", sa.Date(), nullable=True),
        sa.Column("counters", sa.JSON(), nullable=False),
        sa.Column("counter_due_on", sa.Date(), nullable=True),
        sa.Column("counter_filed_on", sa.Date(), nullable=True),
        sa.Column("reply_filed_on", sa.Date(), nullable=True),
        sa.Column("checklist", sa.JSON(), nullable=False),
        sa.Column("disposed_on", sa.Date(), nullable=True),
        sa.Column("disposal_result", sa.String(20), nullable=False),
        sa.Column("disposal_text", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_writs_org_kind", "writs", ["organisation_id", "kind"])
    op.create_index("ix_writs_org_client", "writs", ["organisation_id", "client_id"])
    op.create_index("ix_writs_org_matter", "writs", ["organisation_id", "matter_id"])
    op.create_index("ix_writs_org_parent", "writs", ["organisation_id", "parent_writ_id"])


def downgrade() -> None:
    for name in ("ix_writs_org_parent", "ix_writs_org_matter", "ix_writs_org_client", "ix_writs_org_kind"):
        op.drop_index(name, table_name="writs")
    op.drop_table("writs")
