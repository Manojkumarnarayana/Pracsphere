"""gap1 P1-04: gst_notices (minimal GST notice intake, pushed to the PracHub notice register)

Revision ID: 0008_p104
Revises: 0007

New table only. Downgrade drops exactly what upgrade added.
"""
from alembic import op
import sqlalchemy as sa


revision = '0008_p104'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('gst_notices',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
    sa.Column('form', sa.String(length=20), nullable=False),
    sa.Column('reference_no', sa.String(length=80), nullable=False),
    sa.Column('subject', sa.String(length=300), nullable=False),
    sa.Column('period', sa.String(length=40), nullable=False),
    sa.Column('issue_date', sa.Date(), nullable=True),
    sa.Column('received_date', sa.Date(), nullable=True),
    sa.Column('reply_due', sa.Date(), nullable=True),
    sa.Column('hearing_date', sa.Date(), nullable=True),
    sa.Column('order_date', sa.Date(), nullable=True),
    sa.Column('limitation_date', sa.Date(), nullable=True),
    sa.Column('outcome', sa.Text(), nullable=False),
    sa.Column('demand_amount', sa.Numeric(precision=18, scale=2), nullable=True),
    sa.Column('amount_paid', sa.Numeric(precision=18, scale=2), nullable=True),
    sa.Column('amount_stayed', sa.Numeric(precision=18, scale=2), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('appeal_level', sa.String(length=80), nullable=False),
    sa.Column('assignee_user_id', sa.Uuid(), nullable=True),
    sa.Column('notes', sa.Text(), nullable=False),
    sa.Column('created_by', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['assignee_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_gst_notices_taxpayer_id'), 'gst_notices', ['taxpayer_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_gst_notices_taxpayer_id'), table_name='gst_notices')
    op.drop_table('gst_notices')
