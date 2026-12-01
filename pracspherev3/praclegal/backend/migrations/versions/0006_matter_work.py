"""Matter work model: parallel pipelines, stages, dependencies, sprints and the matter mind map.

Revision ID: 0006_matter_work
Revises: 0005_module_state_reviews

Sai's requirements §19-22 (2026-11-06). Additive only: seven new tables, no existing table or record is changed.
Downgrade drops the tables (pipelines, sprints and user-made mind-map nodes and links are lost).
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_matter_work"
down_revision = "0005_module_state_reviews"
branch_labels = None
depends_on = None


def _org() -> sa.Column:
    return sa.Column("organisation_id", sa.String(36), sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False)


def _ts(name: str, nullable: bool = False) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def upgrade() -> None:
    op.create_table("work_pipelines",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), sa.ForeignKey("records.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_id", sa.String(36), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("template_key", sa.String(60), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("owner_user_id", sa.String(36), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("updated_at"), _ts("closed_at", True),
    )
    op.create_index("ix_work_pipelines_matter", "work_pipelines", ["organisation_id", "matter_id"])
    op.create_table("work_stages",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("pipeline_id", sa.String(36), sa.ForeignKey("work_pipelines.id", ondelete="CASCADE"), nullable=False),
        sa.Column("matter_id", sa.String(36), nullable=False),
        sa.Column("name", sa.String(250), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("owner_user_id", sa.String(36), nullable=True),
        sa.Column("owner_name", sa.String(200), nullable=False),
        sa.Column("priority", sa.String(10), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        _ts("started_at", True),
        sa.Column("started_by", sa.String(36), nullable=True),
        _ts("completed_at", True),
        sa.Column("completed_by", sa.String(36), nullable=True),
        sa.Column("blocker_note", sa.Text(), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), nullable=False),
        sa.Column("approved_by", sa.String(36), nullable=True),
        _ts("approved_at", True),
        sa.Column("sprint_id", sa.String(36), nullable=True),
        sa.Column("linked_kind", sa.String(40), nullable=True),
        sa.Column("linked_id", sa.String(36), nullable=True),
        sa.Column("estimate_points", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("updated_at"),
    )
    op.create_index("ix_work_stages_pipeline", "work_stages", ["organisation_id", "pipeline_id", "position"])
    op.create_index("ix_work_stages_matter", "work_stages", ["organisation_id", "matter_id"])
    op.create_index("ix_work_stages_sprint", "work_stages", ["organisation_id", "sprint_id"])
    op.create_table("work_dependencies",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), nullable=False),
        sa.Column("predecessor_id", sa.String(36), sa.ForeignKey("work_stages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("successor_id", sa.String(36), sa.ForeignKey("work_stages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(2), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("gate", sa.String(30), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("condition", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("deleted_at", True),
    )
    op.create_index("ix_work_dependencies_matter", "work_dependencies", ["organisation_id", "matter_id"])
    op.create_table("work_sprints",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("retrospective", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("updated_at"), _ts("closed_at", True),
    )
    op.create_index("ix_work_sprints_org", "work_sprints", ["organisation_id", "status"])
    op.create_table("mind_nodes",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("label", sa.String(300), nullable=False),
        sa.Column("detail", sa.Text(), nullable=False),
        sa.Column("document_id", sa.String(36), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("updated_at"), _ts("deleted_at", True),
    )
    op.create_index("ix_mind_nodes_matter", "mind_nodes", ["organisation_id", "matter_id"])
    op.create_table("mind_links",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), nullable=False),
        sa.Column("source_ref", sa.String(80), nullable=False),
        sa.Column("target_ref", sa.String(80), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=False),
        _ts("created_at"), _ts("deleted_at", True),
        sa.Column("deleted_by", sa.String(36), nullable=True),
    )
    op.create_index("ix_mind_links_matter", "mind_links", ["organisation_id", "matter_id"])
    op.create_table("mind_layout",
        sa.Column("id", sa.String(36), primary_key=True), _org(),
        sa.Column("matter_id", sa.String(36), nullable=False),
        sa.Column("ref", sa.String(80), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("collapsed", sa.Boolean(), nullable=False),
        sa.Column("updated_by", sa.String(36), nullable=False),
        _ts("updated_at"),
        sa.UniqueConstraint("matter_id", "ref", name="uq_mind_layout_ref"),
    )


def downgrade() -> None:
    op.drop_table("mind_layout")
    op.drop_index("ix_mind_links_matter", table_name="mind_links")
    op.drop_table("mind_links")
    op.drop_index("ix_mind_nodes_matter", table_name="mind_nodes")
    op.drop_table("mind_nodes")
    op.drop_index("ix_work_sprints_org", table_name="work_sprints")
    op.drop_table("work_sprints")
    op.drop_index("ix_work_dependencies_matter", table_name="work_dependencies")
    op.drop_table("work_dependencies")
    op.drop_index("ix_work_stages_sprint", table_name="work_stages")
    op.drop_index("ix_work_stages_matter", table_name="work_stages")
    op.drop_index("ix_work_stages_pipeline", table_name="work_stages")
    op.drop_table("work_stages")
    op.drop_index("ix_work_pipelines_matter", table_name="work_pipelines")
    op.drop_table("work_pipelines")
