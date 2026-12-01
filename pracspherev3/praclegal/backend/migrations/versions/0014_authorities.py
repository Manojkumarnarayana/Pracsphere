"""Government authorities master; an FIR points at its police station.

Revision ID: 0014_authorities
Revises: 0013_fir_progress

Sai, 2026-11-10: the "To whom?" of letters as structured, saved records instead of a typed chunk, with escalation,
RTI first appeal and second appeal as separate authority records linked by key. Additive: one new table and one
nullable column on `firs` (`authority_id`). Downgrade drops both; FIRs keep their typed station and address.
"""

from alembic import op
import sqlalchemy as sa

revision = "0014_authorities"
down_revision = "0013_fir_progress"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "authorities",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("authority_type", sa.String(40), nullable=False, server_default="police_station"),
        sa.Column("department", sa.String(200), nullable=False, server_default=""),
        sa.Column("designation", sa.String(200), nullable=False, server_default=""),
        sa.Column("office_name", sa.String(300), nullable=False),
        sa.Column("address_line1", sa.String(300), nullable=False, server_default=""),
        sa.Column("address_line2", sa.String(300), nullable=False, server_default=""),
        sa.Column("city", sa.String(120), nullable=False, server_default=""),
        sa.Column("mandal", sa.String(120), nullable=False, server_default=""),
        sa.Column("revenue_district", sa.String(120), nullable=False, server_default=""),
        sa.Column("police_unit", sa.String(200), nullable=False, server_default=""),
        sa.Column("state", sa.String(120), nullable=False, server_default="Telangana"),
        sa.Column("pin_code", sa.String(6), nullable=False, server_default=""),
        sa.Column("phone", sa.String(80), nullable=False, server_default=""),
        sa.Column("email", sa.String(320), nullable=False, server_default=""),
        sa.Column("escalation_id", sa.String(36), sa.ForeignKey("authorities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("first_appeal_id", sa.String(36), sa.ForeignKey("authorities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("second_appeal_id", sa.String(36), sa.ForeignKey("authorities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("verified_on", sa.Date(), nullable=True),
        sa.Column("source", sa.String(500), nullable=False, server_default=""),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ai_review", sa.JSON(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_authorities_organisation_id", "authorities", ["organisation_id"])
    op.create_index("ix_authorities_org_type", "authorities", ["organisation_id", "authority_type"])
    with op.batch_alter_table("firs") as batch:
        batch.add_column(sa.Column("authority_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_firs_authority_id", "authorities", ["authority_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("firs") as batch:
        batch.drop_constraint("fk_firs_authority_id", type_="foreignkey")
        batch.drop_column("authority_id")
    op.drop_index("ix_authorities_org_type", table_name="authorities")
    op.drop_index("ix_authorities_organisation_id", table_name="authorities")
    op.drop_table("authorities")
