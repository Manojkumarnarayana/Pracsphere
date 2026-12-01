"""Task status and priority: one set of values (Sai, 2026-11-10).

Revision ID: 0018_task_values
Revises: 0017_merge_heads

Tasks were saved as status "todo" / priority "medium" by some screens and "not_started" / "normal" by the task form.
This maps the older values in every stored task to the form's (app/task_values.py): todo, pending, open ->
not_started; review, in_review -> under_review; done -> completed; medium -> normal. Values already in the set, and
any unknown value, are left as they are. No table changes.

Downgrade leaves the data as it is: the older values cannot be told apart once mapped (todo and pending both became
not_started), and the code before this revision reads not_started / normal correctly.
"""

import sqlalchemy as sa
from alembic import op

revision = "0018_task_values"  # at most 32 characters: Postgres keeps it in alembic_version.version_num varchar(32)
down_revision = "0017_merge_heads"
branch_labels = None
depends_on = None

STATUS = {"todo": "not_started", "pending": "not_started", "open": "not_started", "review": "under_review",
          "in_review": "under_review", "done": "completed"}
PRIORITY = {"medium": "normal"}


def mapped(payload: dict) -> dict | None:
    """The task with older values mapped, or None when nothing changes."""
    out = dict(payload)
    status = str(out.get("status") or "").strip().lower()
    priority = str(out.get("priority") or "").strip().lower()
    if status in STATUS:
        out["status"] = STATUS[status]
    if priority in PRIORITY:
        out["priority"] = PRIORITY[priority]
    return out if out != payload else None


def upgrade() -> None:
    records = sa.table("records", sa.column("id", sa.String), sa.column("kind", sa.String), sa.column("payload", sa.JSON))
    bind = op.get_bind()
    rows = bind.execute(sa.select(records.c.id, records.c.payload).where(records.c.kind == "tasks")).all()
    for row_id, payload in rows:
        if not isinstance(payload, dict):
            continue
        changed = mapped(payload)
        if changed is not None:
            bind.execute(records.update().where(records.c.id == row_id).values(payload=changed))


def downgrade() -> None:
    pass
