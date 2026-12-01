"""merge gap1 P1-07 (compliance engine) with the joined P1-04/06/09 head

No schema change. P1-07 branched from 0003 in parallel with 0005_merge_p1_gap1; this joins them into one head.

Revision ID: 0006_merge_p107
Revises: 0005_merge_p1_gap1, 0004_p107_compliance
Create Date: 2026-11-04
"""
from typing import Sequence, Union


revision: str = '0006_merge_p107'
down_revision: Union[str, Sequence[str], None] = ('0005_merge_p1_gap1', '0004_p107_compliance')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
