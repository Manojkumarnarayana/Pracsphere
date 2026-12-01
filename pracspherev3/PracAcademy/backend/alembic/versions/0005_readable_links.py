"""Readable links (2026-11-21): ``slug`` on courses (unique in the firm) and on lessons (unique in the course).

Existing courses and contents get a slug made from their title, oldest first, with -2, -3 ... on a clash. The rules are
frozen here (migrations never import app code); the app's own copy is ``app/services/slugs.py``.

Revision ID: 0005_readable_links
Revises: 0004_completion_stamp
Create Date: 2026-11-21
"""
import re
import unicodedata
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0005_readable_links'
down_revision: Union[str, None] = '0004_completion_stamp'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MAX_LEN = 80
RESERVED_LESSON = {"edit", "certificate", "lessons"}


def _is_uuid(v: str) -> bool:
    try:
        uuid.UUID(v)
        return True
    except ValueError:
        return False


def _slugify(title: str, fallback: str) -> str:
    text = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"&", " and ", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > MAX_LEN:
        text = text[:MAX_LEN].rsplit("-", 1)[0] if "-" in text[:MAX_LEN] else text[:MAX_LEN]
    return text or fallback


def _unique(base: str, taken: set, reserved: set) -> str:
    if base not in taken and base not in reserved and not _is_uuid(base):
        return base
    n = 2
    while True:
        tail = f"-{n}"
        cand = base[:MAX_LEN - len(tail)].rstrip("-") + tail
        if cand not in taken:
            return cand
        n += 1


def upgrade() -> None:
    with op.batch_alter_table('courses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('slug', sa.String(length=80), server_default=sa.text("''"), nullable=False))
    with op.batch_alter_table('lessons', schema=None) as batch_op:
        batch_op.add_column(sa.Column('slug', sa.String(length=80), server_default=sa.text("''"), nullable=False))

    bind = op.get_bind()
    courses = sa.table('courses', sa.column('id'), sa.column('tenant_id'), sa.column('title'), sa.column('slug'),
                       sa.column('created_at'))
    lessons = sa.table('lessons', sa.column('id'), sa.column('course_id'), sa.column('title'), sa.column('slug'),
                       sa.column('sequence'), sa.column('created_at'))
    taken_c: dict = {}
    for cid, tenant, title in bind.execute(sa.select(courses.c.id, courses.c.tenant_id, courses.c.title)
                                           .order_by(courses.c.created_at, courses.c.id)).all():
        taken = taken_c.setdefault(tenant, set())
        slug = _unique(_slugify(title, "course"), taken, set())
        taken.add(slug)
        bind.execute(courses.update().where(courses.c.id == cid).values(slug=slug))
    taken_l: dict = {}
    for lid, cid, title in bind.execute(sa.select(lessons.c.id, lessons.c.course_id, lessons.c.title)
                                        .order_by(lessons.c.course_id, lessons.c.sequence, lessons.c.created_at)).all():
        taken = taken_l.setdefault(cid, set())
        slug = _unique(_slugify(title, "content"), taken, RESERVED_LESSON)
        taken.add(slug)
        bind.execute(lessons.update().where(lessons.c.id == lid).values(slug=slug))

    with op.batch_alter_table('courses', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_course_slug', ['tenant_id', 'slug'])
    with op.batch_alter_table('lessons', schema=None) as batch_op:
        batch_op.create_unique_constraint('uq_lesson_slug', ['course_id', 'slug'])


def downgrade() -> None:
    with op.batch_alter_table('lessons', schema=None) as batch_op:
        batch_op.drop_constraint('uq_lesson_slug', type_='unique')
        batch_op.drop_column('slug')
    with op.batch_alter_table('courses', schema=None) as batch_op:
        batch_op.drop_constraint('uq_course_slug', type_='unique')
        batch_op.drop_column('slug')
