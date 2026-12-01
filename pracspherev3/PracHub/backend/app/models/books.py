"""Books of record per party (gap1 P1-05, decision D5; PLATFORM-CONTRACTS.md "GST and books ownership (P1-05)").

`party_books_settings`: which system keeps a company's books, `pracfinance` (PracFinance ledger) or `tally` (Tally,
through the PracSync bridge). One row per party per tenant; no row = not set (apps keep today's behaviour). PracFinance
refuses ledger posting for a `tally` company and PracSync refuses Tally write-back for a `pracfinance` company; each app
keeps a local copy read from here, so posting never depends on PracHub being up.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import UTCDateTime, UUIDPk

BOOKS_SYSTEMS = {"pracfinance": "PracFinance", "tally": "Tally (through PracSync)"}


class PartyBooksSetting(UUIDPk, Base):
    __tablename__ = "party_books_settings"
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    party_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("parties.id", ondelete="CASCADE"), nullable=False, index=True)
    books_system: Mapped[str] = mapped_column(String(20), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    set_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    set_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    __table_args__ = (UniqueConstraint("tenant_id", "party_id", name="uq_party_books_setting"),)
