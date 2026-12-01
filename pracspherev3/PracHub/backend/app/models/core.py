"""Tables every app has: local user mirror, audit log and the activity-event outbox."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import Timestamps, UTCDateTime, UUIDPk


class User(UUIDPk, Timestamps, Base):
    """Local mirror of a PracAuth person, created just in time at first sign-in. The PracAuth grant is the source of
    truth for `level`; it is re-applied on every request."""

    __tablename__ = "users"
    pracauth_user_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)  # PracAuth tid
    email: Mapped[str] = mapped_column(String(254), default="", nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)  # admin|manager|member|viewer
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # local suspension
    last_seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AuditLog(Base):
    """Written in the same transaction as the change it records. No FKs, so history survives deletions."""

    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)  # == event_id
    ts: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False, index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    actor_kind: Mapped[str] = mapped_column(String(16), default="staff", nullable=False)  # staff|client|system|service
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    entity_label: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    party_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    tenant_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)  # whose firm; the audit view filters on it
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ip: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    meta: Mapped[dict] = mapped_column("metadata", JSON, default=dict, nullable=False)


class OutboxEvent(Base):
    """Activity events waiting to be delivered to PracHub (POST /api/events/ingest)."""

    __tablename__ = "outbox_events"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)  # event_id
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    last_error: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (Index("ix_outbox_pending", "sent_at", "next_attempt_at"),)
