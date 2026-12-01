"""Course catalogue (2026-11-20): track (functional|technical), category and the built-in library key on courses.

Existing courses go to the Functional track with no category (shown as "Other").

Revision ID: 0003_catalogue
Revises: 0002_roadmap
Create Date: 2026-11-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0003_catalogue'
down_revision: Union[str, None] = '0002_roadmap'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('courses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('track', sa.String(length=16), server_default=sa.text("'functional'"), nullable=False))
        batch_op.add_column(sa.Column('category', sa.String(length=40), server_default=sa.text("''"), nullable=False))
        batch_op.add_column(sa.Column('library_key', sa.String(length=80), server_default=sa.text("''"), nullable=False))
        batch_op.create_index(batch_op.f('ix_courses_track'), ['track'], unique=False)
        batch_op.create_index(batch_op.f('ix_courses_library_key'), ['library_key'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('courses', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_courses_library_key'))
        batch_op.drop_index(batch_op.f('ix_courses_track'))
        batch_op.drop_column('library_key')
        batch_op.drop_column('category')
        batch_op.drop_column('track')
