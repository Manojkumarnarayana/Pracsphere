"""Bulk imports (gap1 P2-08; decisions D-P208-1 to D-P208-4).

* `import_batches`: one uploaded file of one kind (`parties`, `contacts`, `services`, `engagements`): its headers, the
  column mapping, the status (`uploaded | previewed | committed | undone`), counts and who did what when. The file itself is
  not kept; its rows are (needed to run the dry run again and to commit again after an undo).
* `import_rows`: one row of the file: the raw values by header, the row's status after the last dry run, commit or undo,
  the messages that explain it, the duplicate it matched and the record it created (`entity_type`, `entity_id`).
Every query filters on `tenant_id`. Records are created through the normal services, so their own audit rows and events
are written as for a manual create.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import Timestamps, UTCDateTime, UUIDPk

IMPORT_KINDS = ("parties", "contacts", "services", "engagements")
BATCH_STATUSES = ("uploaded", "previewed", "committed", "undone")
# ok: will be created | error: cannot be created (messages say why) | duplicate: already exists, skipped |
# possible_duplicate: looks like an existing record, skipped unless decision=create | created | failed: commit-time error |
# skipped: the person chose not to import it | undone: the created record was removed by undo |
# kept: undo kept the record (messages say why)
ROW_STATUSES = ("pending", "ok", "error", "duplicate", "possible_duplicate", "skipped", "created", "failed", "undone", "kept")
DECISIONS = ("auto", "create", "skip")


class ImportBatch(UUIDPk, Timestamps, Base):
    __tablename__ = "import_batches"
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    filename: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    file_format: Mapped[str] = mapped_column(String(10), default="csv", nullable=False)  # csv | xlsx
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="uploaded", nullable=False)
    headers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    mapping: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # header -> field ("" = ignore)
    mapping_checked: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # the mapping of the last dry run
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    counts: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # status -> rows, after the last step
    created_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_by_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    previewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    previewed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    committed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    committed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    undone_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    undone_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    commits: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    __table_args__ = (Index("ix_import_batches_tenant", "tenant_id", "kind", "file_sha256"),)


class ImportRow(UUIDPk, Base):
    __tablename__ = "import_rows"
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    row_no: Mapped[int] = mapped_column(Integer, nullable=False)  # spreadsheet row number (header = 1)
    data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # header -> raw text
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    messages: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # [{field, code, message, level}]
    duplicate_of: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {entity_type, id, label, reason, score}
    decision: Mapped[str] = mapped_column(String(10), default="auto", nullable=False)
    entity_type: Mapped[str] = mapped_column(String(20), default="", nullable=False)  # party | contact | service | engagement
    entity_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    entity_label: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("batch_id", "row_no", name="uq_import_row_no"),)
