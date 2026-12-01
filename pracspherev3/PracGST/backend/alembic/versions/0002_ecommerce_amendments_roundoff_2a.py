"""E-commerce operator (GSTR-1 table 14), amendments (9A), invoice round-off, GSTR-2A/2B source.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('gstr2b_entries', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source', sa.String(length=2), nullable=False, server_default='2B'))

    with op.batch_alter_table('invoices', schema=None) as batch_op:
        batch_op.add_column(sa.Column('ecom_gstin', sa.String(length=15), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('amends_id', sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column('revision', sa.Integer(), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('round_off', sa.Numeric(precision=18, scale=2), nullable=False, server_default='0'))
        batch_op.drop_constraint('uq_invoice_identity', type_='unique')
        batch_op.create_unique_constraint('uq_invoice_identity', ['taxpayer_id', 'direction', 'doc_type', 'invoice_no',
                                                                  'party_gstin', 'revision'])
        batch_op.create_foreign_key('fk_invoices_amends_id', 'invoices', ['amends_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('invoices', schema=None) as batch_op:
        batch_op.drop_constraint('fk_invoices_amends_id', type_='foreignkey')
        batch_op.drop_constraint('uq_invoice_identity', type_='unique')
        batch_op.create_unique_constraint('uq_invoice_identity', ['taxpayer_id', 'direction', 'doc_type', 'invoice_no', 'party_gstin'])
        batch_op.drop_column('round_off')
        batch_op.drop_column('revision')
        batch_op.drop_column('amends_id')
        batch_op.drop_column('ecom_gstin')

    with op.batch_alter_table('gstr2b_entries', schema=None) as batch_op:
        batch_op.drop_column('source')
