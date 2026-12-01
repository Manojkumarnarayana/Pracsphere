"""tenant settings, notifications, recently used, sub-deed parent, reviewer employee ids, comment anchors

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-31 14:30:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa



revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'tenant_settings',
        sa.Column('tenant_id', sa.String(length=64), nullable=False),
        sa.Column('firm', sa.JSON(), nullable=False),
        sa.Column('letterhead', sa.JSON(), nullable=False),
        sa.Column('numbering_prefix', sa.String(length=10), nullable=False),
        sa.Column('hidden_category_ids', sa.JSON(), nullable=False),
        sa.Column('default_top_margin_mm', sa.Integer(), nullable=True),
        sa.Column('updated_by', sa.String(length=64), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('tenant_id'),
    )
    op.create_table(
        'user_recent_templates',
        sa.Column('user_id', sa.String(length=64), nullable=False),
        sa.Column('template_id', sa.Uuid(), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('use_count', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['template_id'], ['templates.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'template_id'),
    )
    op.create_table(
        'notifications',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('tenant_id', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.String(length=64), nullable=False),
        sa.Column('kind', sa.String(length=40), nullable=False),
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('draft_id', sa.Uuid(), nullable=True),
        sa.Column('actor_name', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_notifications_tenant_id'), 'notifications', ['tenant_id'], unique=False)
    op.create_index(op.f('ix_notifications_user_id'), 'notifications', ['user_id'], unique=False)
    op.create_index(op.f('ix_notifications_created_at'), 'notifications', ['created_at'], unique=False)
    with op.batch_alter_table('templates', schema=None) as b:
        b.add_column(sa.Column('parent_template_id', sa.Uuid(), nullable=True))
        b.create_index(b.f('ix_templates_parent_template_id'), ['parent_template_id'], unique=False)
    with op.batch_alter_table('drafts', schema=None) as b:
        b.add_column(sa.Column('prepared_by_employee_id', sa.String(length=64), nullable=True))
        b.add_column(sa.Column('reviewer_employee_id', sa.String(length=64), nullable=True))
    with op.batch_alter_table('draft_comments', schema=None) as b:
        b.add_column(sa.Column('anchor', sa.JSON(), nullable=False, server_default='{}'))
    with op.batch_alter_table('export_records', schema=None) as b:
        b.add_column(sa.Column('party_id', sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('export_records', schema=None) as b:
        b.drop_column('party_id')
    with op.batch_alter_table('draft_comments', schema=None) as b:
        b.drop_column('anchor')
    with op.batch_alter_table('drafts', schema=None) as b:
        b.drop_column('reviewer_employee_id')
        b.drop_column('prepared_by_employee_id')
    with op.batch_alter_table('templates', schema=None) as b:
        b.drop_index(b.f('ix_templates_parent_template_id'))
        b.drop_column('parent_template_id')
    op.drop_index(op.f('ix_notifications_created_at'), table_name='notifications')
    op.drop_index(op.f('ix_notifications_user_id'), table_name='notifications')
    op.drop_index(op.f('ix_notifications_tenant_id'), table_name='notifications')
    op.drop_table('notifications')
    op.drop_table('user_recent_templates')
    op.drop_table('tenant_settings')
