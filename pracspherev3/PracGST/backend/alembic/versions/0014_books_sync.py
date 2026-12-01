"""Invoices copied from the books in PracBills (contracts 21 and 24)

Revision ID: 0014_books_sync
Revises: 0013_portal_docs

New tables books_links (the PracBills business a taxpayer's invoices come from) and books_sync_items (one row per
document copied, with the version last taken). Downgrade drops exactly what upgrade added.
"""
from alembic import op
import sqlalchemy as sa


revision = '0014_books_sync'
down_revision = '0013_portal_docs'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('books_links',
                    sa.Column('id', sa.Uuid(), nullable=False),
                    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
                    sa.Column('source_app', sa.String(length=20), nullable=False),
                    sa.Column('business_id', sa.String(length=64), nullable=False),
                    sa.Column('business_name', sa.String(length=200), nullable=False),
                    sa.Column('linked_by', sa.String(length=64), nullable=False),
                    sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True),
                    sa.Column('last_result', sa.JSON(), nullable=True),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_books_links_taxpayer_id', 'books_links', ['taxpayer_id'], unique=True)
    op.create_table('books_sync_items',
                    sa.Column('id', sa.Uuid(), nullable=False),
                    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
                    sa.Column('source_app', sa.String(length=20), nullable=False),
                    sa.Column('source_id', sa.String(length=80), nullable=False),
                    sa.Column('invoice_id', sa.Uuid(), nullable=True),
                    sa.Column('direction', sa.String(length=8), nullable=False),
                    sa.Column('number', sa.String(length=60), nullable=False),
                    sa.Column('doc_date', sa.Date(), nullable=True),
                    sa.Column('return_period', sa.String(length=6), nullable=False),
                    sa.Column('books_total', sa.Numeric(18, 2), nullable=False),
                    sa.Column('source_updated_at', sa.String(length=40), nullable=False),
                    sa.Column('status', sa.String(length=16), nullable=False),
                    sa.Column('message', sa.String(length=500), nullable=False),
                    sa.Column('synced_at', sa.DateTime(timezone=True), nullable=False),
                    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
                    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], ondelete='SET NULL'),
                    sa.PrimaryKeyConstraint('id'),
                    sa.UniqueConstraint('taxpayer_id', 'source_app', 'source_id', name='uq_books_sync_item'))
    op.create_index('ix_books_sync_items_taxpayer_id', 'books_sync_items', ['taxpayer_id'])
    op.create_index('ix_books_sync_items_invoice_id', 'books_sync_items', ['invoice_id'])
    op.create_index('ix_books_sync_items_return_period', 'books_sync_items', ['return_period'])


def downgrade() -> None:
    op.drop_table('books_sync_items')
    op.drop_table('books_links')
