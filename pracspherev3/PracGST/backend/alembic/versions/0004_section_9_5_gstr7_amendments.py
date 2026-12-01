"""Section 9(5) supplies, GSTR-7 (TDS) deductors, GSTR-7/8 amendments.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('ecom_tcs_entries', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kind', sa.String(length=3), nullable=False, server_default='tcs'))
        batch_op.add_column(sa.Column('original_period', sa.String(length=6), nullable=False, server_default=''))
        batch_op.drop_constraint('uq_ecom_tcs', type_='unique')
        batch_op.create_unique_constraint('uq_ecom_tcs', ['taxpayer_id', 'kind', 'period', 'original_period', 'supplier_gstin',
                                                          'to_registered', 'inter_state'])

    with op.batch_alter_table('invoices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ecom_9_5', sa.String(length=10), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('ecom_supplier_gstin', sa.String(length=15), nullable=False, server_default=''))

    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.add_column(sa.Column('is_tds_deductor', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table('taxpayers', schema=None) as batch_op:
        batch_op.drop_column('is_tds_deductor')

    with op.batch_alter_table('invoices', schema=None) as batch_op:
        batch_op.drop_column('ecom_supplier_gstin')
        batch_op.drop_column('ecom_9_5')

    with op.batch_alter_table('ecom_tcs_entries', schema=None) as batch_op:
        batch_op.drop_constraint('uq_ecom_tcs', type_='unique')
        batch_op.create_unique_constraint('uq_ecom_tcs', ['taxpayer_id', 'period', 'supplier_gstin', 'to_registered', 'inter_state'])
        batch_op.drop_column('original_period')
        batch_op.drop_column('kind')
