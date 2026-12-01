"""merge gap1 P2-08 (imports) and P3-03 (PracTrade compliance rules)

No schema change. Both branched from 0007_merge_p102 in parallel; this joins them into one head.

Revision ID: 0009_merge_p208_p303
Revises: 0008_p208_imports, 0008_p303_trade_rules
Create Date: 2026-11-04
"""
from typing import Sequence, Union


revision: str = '0009_merge_p208_p303'
down_revision: Union[str, Sequence[str], None] = ('0008_p208_imports', '0008_p303_trade_rules')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
