"""gap1 P2-01: GST registration services and appeals (gst_service_jobs), notice hearings, reply drafts

Revision ID: 0009_p201
Revises: 0008_p104

New tables gst_service_jobs and gst_notice_hearings; nullable / defaulted columns on gst_notices. Downgrade drops exactly
what upgrade added.
"""
from alembic import op
import sqlalchemy as sa


revision = '0009_p201'
down_revision = '0008_p104'
branch_labels = None
depends_on = None

NOTICE_COLUMNS = [
    sa.Column('order_communicated_date', sa.Date(), nullable=True),
    sa.Column('reply_draft_text', sa.Text(), server_default='', nullable=False),
    sa.Column('reply_draft_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('draftdesk_draft_id', sa.String(length=64), nullable=True),
    sa.Column('draftdesk_draft_no', sa.String(length=40), nullable=True),
    sa.Column('draftdesk_url', sa.String(length=300), nullable=True),
    sa.Column('draftdesk_status', sa.String(length=30), nullable=True),
]


def upgrade() -> None:
    op.create_table('gst_notice_hearings',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('notice_id', sa.Uuid(), nullable=False),
    sa.Column('hearing_date', sa.Date(), nullable=False),
    sa.Column('mode', sa.String(length=16), nullable=False),
    sa.Column('attended_by', sa.String(length=200), nullable=False),
    sa.Column('outcome', sa.Text(), nullable=False),
    sa.Column('adjourned_to', sa.Date(), nullable=True),
    sa.Column('created_by', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['notice_id'], ['gst_notices.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_gst_notice_hearings_notice_id'), 'gst_notice_hearings', ['notice_id'], unique=False)
    op.create_table('gst_service_jobs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=24), nullable=False),
    sa.Column('notice_id', sa.Uuid(), nullable=True),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('event_date', sa.Date(), nullable=True),
    sa.Column('facts', sa.JSON(), nullable=False),
    sa.Column('documents', sa.JSON(), nullable=False),
    sa.Column('checklist', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('draft_text', sa.Text(), nullable=False),
    sa.Column('draft_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('draftdesk_draft_id', sa.String(length=64), nullable=True),
    sa.Column('draftdesk_draft_no', sa.String(length=40), nullable=True),
    sa.Column('draftdesk_url', sa.String(length=300), nullable=True),
    sa.Column('draftdesk_status', sa.String(length=30), nullable=True),
    sa.Column('arn', sa.String(length=32), nullable=True),
    sa.Column('filed_date', sa.Date(), nullable=True),
    sa.Column('pre_deposit_paid_amount', sa.Numeric(precision=18, scale=2), nullable=True),
    sa.Column('pre_deposit_paid_date', sa.Date(), nullable=True),
    sa.Column('outcome', sa.Text(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=False),
    sa.Column('assignee_user_id', sa.Uuid(), nullable=True),
    sa.Column('created_by', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['assignee_user_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['notice_id'], ['gst_notices.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_gst_service_jobs_notice_id'), 'gst_service_jobs', ['notice_id'], unique=False)
    op.create_index(op.f('ix_gst_service_jobs_taxpayer_id'), 'gst_service_jobs', ['taxpayer_id'], unique=False)
    with op.batch_alter_table('gst_notices') as b:
        for col in NOTICE_COLUMNS:
            b.add_column(col.copy())


def downgrade() -> None:
    with op.batch_alter_table('gst_notices') as b:
        for col in reversed(NOTICE_COLUMNS):
            b.drop_column(col.name)
    op.drop_index(op.f('ix_gst_service_jobs_taxpayer_id'), table_name='gst_service_jobs')
    op.drop_index(op.f('ix_gst_service_jobs_notice_id'), table_name='gst_service_jobs')
    op.drop_table('gst_service_jobs')
    op.drop_index(op.f('ix_gst_notice_hearings_notice_id'), table_name='gst_notice_hearings')
    op.drop_table('gst_notice_hearings')
