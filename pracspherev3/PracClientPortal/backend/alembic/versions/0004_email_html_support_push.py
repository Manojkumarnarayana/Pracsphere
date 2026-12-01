"""email_messages.body_html (HTML e-mails, D-27); service-request push state for PracSupport (D-28)

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-27 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('email_messages', schema=None) as batch_op:
        batch_op.add_column(sa.Column('body_html', sa.Text(), nullable=False, server_default=''))
    with op.batch_alter_table('service_requests', schema=None) as batch_op:
        batch_op.add_column(sa.Column('support_status_pushed', sa.String(length=20), nullable=False, server_default=''))
    with op.batch_alter_table('service_request_messages', schema=None) as batch_op:
        batch_op.add_column(sa.Column('pushed_at', sa.DateTime(timezone=True), nullable=True))
    # what exists already is not pushed again: old messages count as delivered, the current status as known to PracSupport
    op.execute("UPDATE service_request_messages SET pushed_at = created_at")
    op.execute("UPDATE service_requests SET support_status_pushed = status")


def downgrade() -> None:
    with op.batch_alter_table('service_request_messages', schema=None) as batch_op:
        batch_op.drop_column('pushed_at')
    with op.batch_alter_table('service_requests', schema=None) as batch_op:
        batch_op.drop_column('support_status_pushed')
    with op.batch_alter_table('email_messages', schema=None) as batch_op:
        batch_op.drop_column('body_html')
