"""bank accounts: bank key (unique per business), account kind, archived_at (archive replaces delete)

Existing accounts get a key from the bank's first word and the last four digits of the account number ("ICICI0023"),
made unique per business, before the unique constraint is added.

Revision ID: 0006_bank_key
Revises: 0005_identity_bank
Create Date: 2026-11-11 22:40:00
"""
import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0006_bank_key'
down_revision: Union[str, None] = '0005_identity_bank'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _key(bank_name: str, account_no: str, name: str, account_type: str) -> str:
    """Same rule as services/banking.suggest_key, frozen here so the migration never changes with the app code."""
    word = (bank_name or "").strip().upper().split(" ")[0] if (bank_name or "").strip() else ""
    head = re.sub(r"[^A-Z0-9]", "", word)[:8]
    if not head:
        head = "".join(w[0] for w in re.findall(r"[A-Za-z0-9]+", name or "")).upper()[:6] or ("CARD" if account_type == "credit_card" else "BANK")
    digits = re.sub(r"\D", "", account_no or "")[-4:]
    return (head + digits)[:18] if len(head + digits) >= 2 else head + "01"


def upgrade() -> None:
    with op.batch_alter_table('bank_accounts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('bank_key', sa.String(length=20), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('account_kind', sa.String(length=20), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True))

    conn = op.get_bind()
    acct = sa.table('bank_accounts', sa.column('id', sa.Uuid()), sa.column('business_id', sa.Uuid()), sa.column('name', sa.String()),
                    sa.column('bank_name', sa.String()), sa.column('account_no', sa.String()), sa.column('account_type', sa.String()),
                    sa.column('bank_key', sa.String()), sa.column('created_at', sa.DateTime(timezone=True)))
    taken: dict = {}
    for r in conn.execute(sa.select(acct.c.id, acct.c.business_id, acct.c.name, acct.c.bank_name, acct.c.account_no,
                                    acct.c.account_type).order_by(acct.c.created_at)).all():
        used = taken.setdefault(r.business_id, set())
        base = _key(r.bank_name, r.account_no, r.name, r.account_type)
        key, n = base, 2
        while key in used:
            key, n = f"{base}-{n}", n + 1
        used.add(key)
        conn.execute(acct.update().where(acct.c.id == r.id).values(bank_key=key))

    with op.batch_alter_table('bank_accounts', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_bank_account_key', ['business_id', 'bank_key'])


def downgrade() -> None:
    with op.batch_alter_table('bank_accounts', schema=None) as batch_op:
        batch_op.drop_constraint('uq_bank_account_key', type_='unique')
        batch_op.drop_column('archived_at')
        batch_op.drop_column('account_kind')
        batch_op.drop_column('bank_key')
