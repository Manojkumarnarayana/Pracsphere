"""GSTR-9C / GSTR-6 / RFD-01 / GSTR-10 workings; ISD flag

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa


revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('return_workings',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
    sa.Column('return_type', sa.String(length=10), nullable=False),
    sa.Column('period', sa.String(length=16), nullable=False),
    sa.Column('data', sa.JSON(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('taxpayer_id', 'return_type', 'period', name='uq_return_working')
    )
    with op.batch_alter_table('return_workings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_return_workings_taxpayer_id'), ['taxpayer_id'], unique=False)

    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_isd', sa.Boolean(), nullable=False, server_default=sa.false()))



def downgrade() -> None:
    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.drop_column('is_isd')

    with op.batch_alter_table('return_workings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_return_workings_taxpayer_id'))

    op.drop_table('return_workings')
