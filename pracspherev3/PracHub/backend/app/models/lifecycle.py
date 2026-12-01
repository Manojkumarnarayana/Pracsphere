"""Lead → engagement → job → invoice lifecycle bookkeeping (gap1 P1-02, PLATFORM-CONTRACTS.md contract 10 "Lifecycle").

`engagement_handoffs`: one row per outbound call PracHub makes for an engagement ("Start work": the pracworkos job and the
pracROC work order per service). It records the outcome (`ok | failed`), the last error and the attempts, so failures are
visible on the engagement and "Start work" can be pressed again to retry. The records themselves live in the apps and are
registered as `engagement_links`; this table never copies them.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import UTCDateTime, UUIDPk

HANDOFF_STATUSES = ("ok", "failed")


class EngagementHandoff(UUIDPk, Base):
    __tablename__ = "engagement_handoffs"
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id", ondelete="CASCADE"), nullable=False,
                                                     index=True)
    step: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g. job:ROC-ANNUAL, work_order:ROC-ANNUAL
    app_key: Mapped[str] = mapped_column(String(40), nullable=False)
    record_type: Mapped[str] = mapped_column(String(40), nullable=False)
    record_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="failed", nullable=False)
    last_error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("engagement_id", "step", name="uq_engagement_handoff_step"),)
