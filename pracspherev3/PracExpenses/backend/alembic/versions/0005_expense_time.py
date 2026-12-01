"""Optional time on expenses, shown under the date (Sai, 18-11-2026)

Revision ID: 0005_expense_time
Revises: 0004_category_tree_gst
Create Date: 2026-11-18 17:05:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0005_expense_time'
down_revision: Union[str, None] = '0004_category_tree_gst'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('expenses') as b:
        b.add_column(sa.Column('expense_time', sa.Time(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('expenses') as b:
        b.drop_column('expense_time')
