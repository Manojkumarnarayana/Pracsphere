import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.crypto import EncryptedText
from app.db import Base

# leads.webhook_status values
PENDING = "pending"  # saved, delivery not finished (or the process died mid-delivery)
SENT = "sent"  # webhook answered 2xx
FAILED = "failed"  # webhook error / timeout; `python -m app.retry_webhooks` resends
NOT_CONFIGURED = "not_configured"  # LEADS_WEBHOOK_URL was unset on arrival; retry_webhooks resends once it is set


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, server_default=text("gen_random_uuid()")
    )
    kind: Mapped[str] = mapped_column(String(20))  # demo | contact | trial
    # PII is encrypted at rest (app/crypto.py, LEADS_PII_KEYS); Python code sees clear text. Lengths are enforced in
    # app/leads.py before encryption.
    name: Mapped[str] = mapped_column(EncryptedText)
    email: Mapped[str] = mapped_column(EncryptedText)
    # HMAC of the lower-cased e-mail: finds a person's rows for an erasure request (python -m app.purge_leads --email).
    email_hash: Mapped[str | None] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(EncryptedText)
    company: Mapped[str | None] = mapped_column(EncryptedText)
    company_size: Mapped[str | None] = mapped_column(String(40))
    industry: Mapped[str | None] = mapped_column(String(100))
    current_tools: Mapped[str | None] = mapped_column(String(500))
    message: Mapped[str | None] = mapped_column(EncryptedText)
    topic: Mapped[str | None] = mapped_column(String(40))
    plan: Mapped[str | None] = mapped_column(String(40))
    source: Mapped[str | None] = mapped_column(String(60))
    # utm_source / utm_medium / utm_campaign / utm_term / utm_content, only the ones the client sent. Stored, not forwarded.
    utm: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    user_agent: Mapped[str | None] = mapped_column(String(500))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now()"))
    webhook_status: Mapped[str] = mapped_column(String(20), default=PENDING, server_default=PENDING)
    webhook_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    webhook_last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)

    __table_args__ = (
        Index("ix_leads_webhook_status_received_at", "webhook_status", "received_at"),
        Index("ix_leads_email_hash", "email_hash"),
    )
