"""merge the parallel gap1 P1 heads (P1-04 notices, P1-06 communications, P1-09 governance)

No schema change. The three batches branched from 0003 in parallel; this joins them so `alembic upgrade head` has one head.
Downgrade to 0003 still works: alembic walks back through each branch.

Revision ID: 0005_merge_p1_gap1
Revises: 0004_p104, 0004_p106_comms, 0004_p109
Create Date: 2026-11-04
"""
from typing import Sequence, Union


revision: str = '0005_merge_p1_gap1'
down_revision: Union[str, Sequence[str], None] = ('0004_p104', '0004_p106_comms', '0004_p109')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
