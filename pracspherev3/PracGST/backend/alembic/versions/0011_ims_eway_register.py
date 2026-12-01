"""IMS decision on inward documents; e-way bill register for GSTR-1 vs e-way bill

Revision ID: 0011_ims_ewb
Revises: 0010_gstn

Nullable IMS columns on gstr2b_entries (accepted / rejected / pending; NULL = no action) and the new table
eway_register_entries (the e-way bill register imported as a file). Downgrade drops exactly what upgrade added.
"""
from alembic import op
import sqlalchemy as sa


revision = '0011_ims_ewb'
down_revision = '0010_gstn'
branch_labels = None
depends_on = None

IMS_COLUMNS = [
    sa.Column('ims_action', sa.String(length=10), nullable=True),
    sa.Column('ims_note', sa.String(length=300), nullable=True),
    sa.Column('ims_by', sa.String(length=64), nullable=True),
    sa.Column('ims_at', sa.DateTime(timezone=True), nullable=True),
]


def upgrade() -> None:
    with op.batch_alter_table('gstr2b_entries') as b:
        for c in IMS_COLUMNS:
            b.add_column(c)
    op.create_table('eway_register_entries',
                    sa.Column('id', sa.Uuid(), nullable=False),
                    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
                    sa.Column('period', sa.String(length=6), nullable=False),
                    sa.Column('eway_bill_no', sa.String(length=12), nullable=False),
                    sa.Column('eway_date', sa.Date(), nullable=True),
                    sa.Column('doc_no', sa.String(length=32), nullable=False),
                    sa.Column('doc_date', sa.Date(), nullable=True),
                    sa.Column('to_gstin', sa.String(length=15), nullable=False, server_default=''),
                    sa.Column('value', sa.Numeric(18, 2), nullable=False, server_default='0'),
                    sa.Column('status', sa.String(length=10), nullable=False, server_default='active'),
                    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('taxpayer_id', 'eway_bill_no', name='uq_eway_register_no'))
    op.create_index('ix_eway_register_entries_taxpayer_id', 'eway_register_entries', ['taxpayer_id'])
    op.create_index('ix_eway_register_entries_period', 'eway_register_entries', ['period'])


def downgrade() -> None:
    op.drop_index('ix_eway_register_entries_period', table_name='eway_register_entries')
    op.drop_index('ix_eway_register_entries_taxpayer_id', table_name='eway_register_entries')
    op.drop_table('eway_register_entries')
    with op.batch_alter_table('gstr2b_entries') as b:
        for c in reversed(IMS_COLUMNS):
            b.drop_column(c.name)
