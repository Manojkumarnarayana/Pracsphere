"""businesses.tax_info (other tax registrations) and business_addresses (branches, warehouses; archived, never deleted)

Revision ID: 0007_tax_addresses
Revises: 0006_bank_key
Create Date: 2026-11-11 23:10:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0007_tax_addresses'
down_revision: Union[str, None] = '0006_bank_key'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('businesses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('tax_info', sa.JSON(), nullable=False, server_default='{}'))
    op.create_table('business_addresses',
    sa.Column('tenant_id', sa.String(length=64), nullable=False),
    sa.Column('business_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('address', sa.Text(), nullable=False),
    sa.Column('city', sa.String(length=100), nullable=False),
    sa.Column('state_code', sa.String(length=2), nullable=False),
    sa.Column('pincode', sa.String(length=10), nullable=False),
    sa.Column('gstin', sa.String(length=15), nullable=False),
    sa.Column('contact_person', sa.String(length=120), nullable=False),
    sa.Column('phone', sa.String(length=40), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('business_id', 'name', name='uq_business_address_name')
    )
    with op.batch_alter_table('business_addresses', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_business_addresses_business_id'), ['business_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_business_addresses_tenant_id'), ['tenant_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('business_addresses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_business_addresses_tenant_id'))
        batch_op.drop_index(batch_op.f('ix_business_addresses_business_id'))
    op.drop_table('business_addresses')
    with op.batch_alter_table('businesses', schema=None) as batch_op:
        batch_op.drop_column('tax_info')
