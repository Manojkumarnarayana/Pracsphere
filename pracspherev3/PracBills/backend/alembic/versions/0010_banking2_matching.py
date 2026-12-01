"""Banking 2.0 part 03: statement lines link to book records through `bank_line_links` (one or more per line, each for all
or part of a record) instead of the single `link_kind` / `link_id` on the line.

Every existing link moves into the table for the line's whole amount (origin matched for matched lines, created for
categorized ones), then the two columns go. Downgrade puts each line's first link back on the line and drops the table.

Revision ID: 0010_banking2_matching
Revises: 0009_banking2_narration
Create Date: 2026-11-12 22:00:00
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0010_banking2_matching'
down_revision: Union[str, None] = '0009_banking2_narration'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'bank_line_links',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('tenant_id', sa.String(length=64), nullable=False),
        sa.Column('business_id', sa.Uuid(), nullable=False),
        sa.Column('bank_account_id', sa.Uuid(), nullable=False),
        sa.Column('line_id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('record_id', sa.String(length=64), nullable=False),
        sa.Column('amount', sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column('origin', sa.String(length=10), nullable=False),
        sa.Column('level', sa.Integer(), nullable=True),
        sa.Column('score', sa.Integer(), nullable=True),
        sa.Column('created_by', sa.String(length=200), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['business_id'], ['businesses.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['bank_account_id'], ['bank_accounts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['line_id'], ['bank_statement_lines.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_bank_line_links_tenant_id', 'bank_line_links', ['tenant_id'])
    op.create_index('ix_bank_line_links_business_id', 'bank_line_links', ['business_id'])
    op.create_index('ix_bank_line_links_bank_account_id', 'bank_line_links', ['bank_account_id'])
    op.create_index('ix_bank_line_links_line_id', 'bank_line_links', ['line_id'])
    op.create_index('ix_bank_line_links_record', 'bank_line_links', ['kind', 'record_id'])

    conn = op.get_bind()
    lines = sa.table('bank_statement_lines', sa.column('id', sa.Uuid()), sa.column('tenant_id'), sa.column('business_id', sa.Uuid()),
                     sa.column('bank_account_id', sa.Uuid()), sa.column('status'), sa.column('link_kind'), sa.column('link_id'),
                     sa.column('deposit', sa.Numeric(18, 2)), sa.column('withdrawal', sa.Numeric(18, 2)),
                     sa.column('updated_at', sa.DateTime(timezone=True)))
    links = sa.table('bank_line_links', sa.column('id', sa.Uuid()), sa.column('tenant_id'), sa.column('business_id', sa.Uuid()),
                     sa.column('bank_account_id', sa.Uuid()), sa.column('line_id', sa.Uuid()), sa.column('kind'),
                     sa.column('record_id'), sa.column('amount', sa.Numeric(18, 2)), sa.column('origin'),
                     sa.column('created_by'), sa.column('created_at', sa.DateTime(timezone=True)))
    rows = conn.execute(sa.select(lines).where(lines.c.link_id != '', lines.c.link_kind != '')).all()
    for r in rows:
        conn.execute(sa.insert(links).values(
            id=uuid.uuid4(), tenant_id=r.tenant_id, business_id=r.business_id, bank_account_id=r.bank_account_id, line_id=r.id,
            kind=r.link_kind, record_id=r.link_id, amount=Decimal(r.deposit or 0) - Decimal(r.withdrawal or 0),
            origin='matched' if r.status == 'matched' else 'created', created_by='',
            created_at=r.updated_at or datetime.now(timezone.utc)))
    with op.batch_alter_table('bank_statement_lines', schema=None) as batch_op:
        batch_op.drop_column('link_kind')
        batch_op.drop_column('link_id')


def downgrade() -> None:
    with op.batch_alter_table('bank_statement_lines', schema=None) as batch_op:
        batch_op.add_column(sa.Column('link_kind', sa.String(length=16), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('link_id', sa.String(length=64), nullable=False, server_default=''))
    conn = op.get_bind()
    lines = sa.table('bank_statement_lines', sa.column('id', sa.Uuid()), sa.column('link_kind'), sa.column('link_id'))
    links = sa.table('bank_line_links', sa.column('line_id', sa.Uuid()), sa.column('kind'), sa.column('record_id'),
                     sa.column('created_at', sa.DateTime(timezone=True)))
    first: dict = {}
    for lid, kind, rid, _ in conn.execute(sa.select(links.c.line_id, links.c.kind, links.c.record_id, links.c.created_at)
                                          .order_by(links.c.created_at)).all():
        first.setdefault(lid, (kind, rid))
    for lid, (kind, rid) in first.items():  # only the first link fits the old columns
        conn.execute(sa.update(lines).where(lines.c.id == lid).values(link_kind=kind, link_id=rid))
    op.drop_index('ix_bank_line_links_record', table_name='bank_line_links')
    op.drop_index('ix_bank_line_links_line_id', table_name='bank_line_links')
    op.drop_index('ix_bank_line_links_bank_account_id', table_name='bank_line_links')
    op.drop_index('ix_bank_line_links_business_id', table_name='bank_line_links')
    op.drop_index('ix_bank_line_links_tenant_id', table_name='bank_line_links')
    op.drop_table('bank_line_links')
