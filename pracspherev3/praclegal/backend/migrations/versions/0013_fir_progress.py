"""FIR register: the police's 90-day progress intimation (s.193(3)(ii) BNSS).

Revision ID: 0013_fir_progress
Revises: 0012_fir_archive

Sai, 2026-11-10 ("the police are legally required to give the victim an update on the progress of the investigation
within 90 days ... I also wanna raise this"). Additive only: when the police's progress update was received and its
reference. The due date is not stored; it is the FIR date + 90 days, worked out when read.
Downgrade drops the two columns.
"""

from alembic import op
import sqlalchemy as sa

revision = "0013_fir_progress"
down_revision = "0012_fir_archive"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("firs", sa.Column("progress_received_on", sa.Date(), nullable=True))
    op.add_column("firs", sa.Column("progress_reference", sa.String(300), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("firs", "progress_reference")
    op.drop_column("firs", "progress_received_on")
