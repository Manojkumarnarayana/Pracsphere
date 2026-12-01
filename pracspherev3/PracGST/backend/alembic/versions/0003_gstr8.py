"""GSTR-8: e-commerce operator flag and TCS entries

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('ecom_tcs_entries',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
    sa.Column('period', sa.String(length=6), nullable=False),
    sa.Column('supplier_gstin', sa.String(length=15), nullable=False),
    sa.Column('supplier_name', sa.String(length=200), nullable=False),
    sa.Column('to_registered', sa.Boolean(), nullable=False),
    sa.Column('inter_state', sa.Boolean(), nullable=False),
    sa.Column('gross_value', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('returned_value', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('net_value', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('igst', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('cgst', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('sgst', sa.Numeric(precision=18, scale=2), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('taxpayer_id', 'period', 'supplier_gstin', 'to_registered', 'inter_state', name='uq_ecom_tcs')
    )
    with op.batch_alter_table('ecom_tcs_entries', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ecom_tcs_entries_period'), ['period'], unique=False)
        batch_op.create_index(batch_op.f('ix_ecom_tcs_entries_taxpayer_id'), ['taxpayer_id'], unique=False)

    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_ecom_operator', sa.Boolean(), nullable=False, server_default=sa.false()))



def downgrade() -> None:
    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.drop_column('is_ecom_operator')

    with op.batch_alter_table('ecom_tcs_entries', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ecom_tcs_entries_taxpayer_id'))
        batch_op.drop_index(batch_op.f('ix_ecom_tcs_entries_period'))

    op.drop_table('ecom_tcs_entries')
