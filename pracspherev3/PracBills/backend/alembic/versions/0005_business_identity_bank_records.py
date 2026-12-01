"""business identity (constitution, date of incorporation, CIN, TAN); bank details become bank account records

Adds the optional identity fields to businesses and account_name / swift / micr to bank_accounts, then moves each
business's old single bank block (businesses.bank JSON) into a bank_accounts row, so the Settings bank tab and the
Banking route share the same records. The JSON column is kept (not read any more) so a downgrade loses nothing.

Revision ID: 0005_identity_bank
Revises: 0004_banking
Create Date: 2026-11-11 22:10:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union
import json
import uuid

from alembic import op
import sqlalchemy as sa


revision: str = '0005_identity_bank'
down_revision: Union[str, None] = '0004_banking'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('businesses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('constitution', sa.String(length=30), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('incorporation_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('cin', sa.String(length=21), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('tan', sa.String(length=10), nullable=False, server_default=''))
    with op.batch_alter_table('bank_accounts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('account_name', sa.String(length=200), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('swift', sa.String(length=11), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('micr', sa.String(length=9), nullable=False, server_default=''))
    _move_bank_blocks()


def _move_bank_blocks() -> None:
    """One bank_accounts row per business whose old bank block has details, unless a row with that account number exists."""
    conn = op.get_bind()
    biz = sa.table('businesses', sa.column('id', sa.Uuid()), sa.column('tenant_id', sa.String()), sa.column('bank', sa.JSON()))
    acct = sa.table('bank_accounts', sa.column('id', sa.Uuid()), sa.column('tenant_id', sa.String()),
                    sa.column('business_id', sa.Uuid()), sa.column('name', sa.String()), sa.column('account_type', sa.String()),
                    sa.column('code', sa.String()), sa.column('description', sa.Text()), sa.column('is_primary', sa.Boolean()),
                    sa.column('is_active', sa.Boolean()), sa.column('account_name', sa.String()), sa.column('bank_name', sa.String()),
                    sa.column('account_no', sa.String()), sa.column('ifsc', sa.String()), sa.column('swift', sa.String()),
                    sa.column('micr', sa.String()), sa.column('branch', sa.String()), sa.column('upi', sa.String()),
                    sa.column('opening_balance', sa.Numeric(18, 2)), sa.column('opening_date', sa.Date()),
                    sa.column('created_at', sa.DateTime(timezone=True)), sa.column('updated_at', sa.DateTime(timezone=True)))
    now = datetime.now(timezone.utc)
    for bid, tenant, bank in conn.execute(sa.select(biz.c.id, biz.c.tenant_id, biz.c.bank)).all():
        if isinstance(bank, str):
            bank = json.loads(bank or "{}")
        bank = {k: str(v or "").strip() for k, v in (bank or {}).items()}
        if not any(bank.get(k) for k in ("account_no", "bank_name", "ifsc", "upi")):
            continue
        rows = conn.execute(sa.select(acct.c.name, acct.c.account_no, acct.c.is_primary).where(acct.c.business_id == bid)).all()
        if bank.get("account_no") and any(r.account_no == bank["account_no"] for r in rows):
            continue
        base = bank.get("bank_name") or "Bank account"
        if bank.get("account_no"):
            base = f"{base} {bank['account_no'][-4:]}"
        taken = {r.name.lower() for r in rows}
        name, n = base[:120], 2
        while name.lower() in taken:
            name, n = f"{base[:110]} ({n})", n + 1
        conn.execute(acct.insert().values(
            id=uuid.uuid4(), tenant_id=tenant, business_id=bid, name=name, account_type="bank", code="", description="",
            is_primary=not any(r.is_primary for r in rows), is_active=True,
            account_name=bank.get("account_name", "")[:200], bank_name=bank.get("bank_name", "")[:120],
            account_no=bank.get("account_no", "")[:40], ifsc=bank.get("ifsc", "").upper()[:11], swift=bank.get("swift", "")[:11],
            micr=bank.get("micr", "")[:9], branch=bank.get("branch", "")[:120], upi=bank.get("upi", "")[:100],
            opening_balance=0, opening_date=None, created_at=now, updated_at=now))


def downgrade() -> None:
    with op.batch_alter_table('bank_accounts', schema=None) as batch_op:
        batch_op.drop_column('micr')
        batch_op.drop_column('swift')
        batch_op.drop_column('account_name')
    with op.batch_alter_table('businesses', schema=None) as batch_op:
        batch_op.drop_column('tan')
        batch_op.drop_column('cin')
        batch_op.drop_column('incorporation_date')
        batch_op.drop_column('constitution')
