"""GST portal layer: saved portal logins, portal reads, taxpayer contact / place-of-business fields

Revision ID: 0010_gstn
Revises: 0009_p201

New tables portal_credentials and portal_fetches; nullable columns on taxpayers (filled by "Get details" from the
portal profile). Downgrade drops exactly what upgrade added.
"""
from alembic import op
import sqlalchemy as sa



revision = '0010_gstn'
down_revision = '0009_p201'
branch_labels = None
depends_on = None

TAXPAYER_COLUMNS = [
    sa.Column('phone', sa.String(length=20), nullable=True),
    sa.Column('contact_person', sa.String(length=200), nullable=True),
    sa.Column('address', sa.Text(), nullable=True),
    sa.Column('city', sa.String(length=100), nullable=True),
    sa.Column('pincode', sa.String(length=6), nullable=True),
    sa.Column('jurisdiction', sa.String(length=300), nullable=True),
]


def upgrade() -> None:
    op.create_table('portal_credentials',
                    sa.Column('id', sa.Uuid(), nullable=False),
                    sa.Column('gstin', sa.String(length=15), nullable=False),
                    sa.Column('username', sa.String(length=80), nullable=False),
                    sa.Column('password_enc', sa.Text(), nullable=True),
                    sa.Column('updated_by', sa.String(length=64), nullable=False),
                    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_portal_credentials_gstin', 'portal_credentials', ['gstin'], unique=True)
    op.create_table('portal_fetches',
                    sa.Column('id', sa.Uuid(), nullable=False),
                    sa.Column('taxpayer_id', sa.Uuid(), nullable=False),
                    sa.Column('gstin', sa.String(length=15), nullable=False),
                    sa.Column('kind', sa.String(length=16), nullable=False),
                    sa.Column('key', sa.String(length=10), nullable=False),
                    sa.Column('ok', sa.Boolean(), nullable=False),
                    sa.Column('result_json', sa.Text(), nullable=True),
                    sa.Column('error', sa.Text(), nullable=True),
                    sa.Column('trail_json', sa.Text(), nullable=True),
                    sa.Column('failure_json', sa.Text(), nullable=True),
                    sa.Column('fetched_by', sa.String(length=64), nullable=False),
                    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
                    sa.ForeignKeyConstraint(['taxpayer_id'], ['taxpayers.id'], ondelete='CASCADE'),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index('ix_portal_fetches_taxpayer_id', 'portal_fetches', ['taxpayer_id'])
    op.create_index('ix_portal_fetch_lookup', 'portal_fetches', ['taxpayer_id', 'kind', 'key', 'fetched_at'])
    with op.batch_alter_table('taxpayers') as b:
        for c in TAXPAYER_COLUMNS:
            b.add_column(c)


def downgrade() -> None:
    with op.batch_alter_table('taxpayers') as b:
        for c in reversed(TAXPAYER_COLUMNS):
            b.drop_column(c.name)
    op.drop_index('ix_portal_fetch_lookup', table_name='portal_fetches')
    op.drop_index('ix_portal_fetches_taxpayer_id', table_name='portal_fetches')
    op.drop_table('portal_fetches')
    op.drop_index('ix_portal_credentials_gstin', table_name='portal_credentials')
    op.drop_table('portal_credentials')
