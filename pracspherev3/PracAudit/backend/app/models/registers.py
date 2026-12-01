"""Client risk, notices, DSC register (spec 03)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, LargeBinary, String, Text, Time, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow
from .base import Tenanted, Timestamps, UTCDateTime, UUIDPk

NOTICE_STATUSES = ["received", "under_review", "reply_drafted", "replied", "hearing_scheduled", "closed", "appeal_filed", "dropped"]
NOTICE_AUTHORITIES = ["ROC/MCA", "Regional Director", "NCLT", "RBI", "SEBI", "EPFO", "ESIC", "Labour Dept", "Municipal",
                      "Income Tax", "GST", "Customs", "Court", "Other"]
DSC_CUSTODY = ["in_office", "with_client", "with_staff", "returned"]


# ---------------- client risk ----------------
class RiskRuleSet(UUIDPk, Tenanted, Base):
    __tablename__ = "risk_rule_sets"
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    factors: Mapped[dict] = mapped_column(JSON, nullable=False)  # key -> {label, per_unit_points, cap, ...}
    level_thresholds: Mapped[dict] = mapped_column(JSON, nullable=False)  # {"critical": 75, "high": 50, "medium": 25}
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("tenant_id", "version", name="uq_rule_set_version"),)


class RiskRun(UUIDPk, Tenanted, Base):
    __tablename__ = "risk_runs"
    rule_set_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("risk_rule_sets.id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="running", nullable=False)  # running|completed|failed
    trigger: Mapped[str] = mapped_column(String(10), default="manual", nullable=False)  # manual|nightly
    clients_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    partial_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class RiskScore(UUIDPk, Base):
    __tablename__ = "risk_scores"
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("risk_runs.id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_set_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("risk_rule_sets.id"), nullable=False)
    party_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(10), nullable=False)
    partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    signals: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    factors: Mapped[list["RiskFactor"]] = relationship(cascade="all, delete-orphan", order_by="RiskFactor.points.desc()")
    actions: Mapped[list["RiskAction"]] = relationship(cascade="all, delete-orphan", order_by="RiskAction.priority")


class RiskFactor(UUIDPk, Base):
    __tablename__ = "risk_factors"
    score_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("risk_scores.id"), nullable=False, index=True)
    factor_key: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    max_points: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    metric_value: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    signal_missing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class RiskAction(UUIDPk, Base):
    __tablename__ = "risk_actions"
    score_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("risk_scores.id"), nullable=False, index=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(300), nullable=False)
    link_hint: Mapped[str] = mapped_column(String(100), default="", nullable=False)


# ---------------- notices ----------------
class Notice(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "notices"
    party_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    authority: Mapped[str] = mapped_column(String(60), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    notice_type: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    notice_reference_no: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    notice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    received_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    response_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    internal_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)  # never in the portal feed
    priority: Mapped[str] = mapped_column(String(8), default="medium", nullable=False)  # low|medium|high|urgent
    status: Mapped[str] = mapped_column(String(20), default="received", nullable=False, index=True)
    assigned_to_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    assigned_to_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    mail_message_id: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    filed_via: Mapped[str] = mapped_column(String(60), default="", nullable=False)


class NoticeStatusHistory(UUIDPk, Base):
    __tablename__ = "notice_status_history"
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id"), nullable=False, index=True)
    old_status: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    remarks: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class NoticeHearing(UUIDPk, Base):
    __tablename__ = "notice_hearings"
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id"), nullable=False, index=True)
    hearing_date: Mapped[date] = mapped_column(Date, nullable=False)
    hearing_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    venue: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    mode: Mapped[str] = mapped_column(String(8), default="physical", nullable=False)
    attendee_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    attendee_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    outcome: Mapped[str] = mapped_column(Text, default="", nullable=False)
    next_hearing_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class NoticeReply(UUIDPk, Base):
    __tablename__ = "notice_replies"
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id"), nullable=False, index=True)
    reply_date: Mapped[date] = mapped_column(Date, nullable=False)
    reply_reference_no: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    reply_type: Mapped[str] = mapped_column(String(12), default="written", nullable=False)  # written|online|in_person
    filed_via: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    vault_document_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    draft_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)


class NoticeDocument(UUIDPk, Base):
    __tablename__ = "notice_documents"
    notice_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notices.id"), nullable=False, index=True)
    vault_document_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    uploaded_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)


# ---------------- DSC register ----------------
class DscCertificate(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "dsc_certificates"
    holder_party_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organisation_party_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    holder_type: Mapped[str] = mapped_column(String(12), default="individual", nullable=False)
    class_type: Mapped[str] = mapped_column(String(20), default="class3_signing", nullable=False)  # class3_signing|encryption|combo
    provider: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    token_serial_number: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    pan_enc: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)  # Fernet; never logged
    pan_last4: Mapped[str] = mapped_column(String(4), default="", nullable=False)  # e.g. "234A" (last four)
    email_masked: Mapped[str] = mapped_column(String(254), default="", nullable=False)
    mobile_masked: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(8), default="active", nullable=False)  # active|expired|revoked
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    custody: Mapped[list["DscCustody"]] = relationship(cascade="all, delete-orphan", order_by="DscCustody.assigned_at")
    renewals: Mapped[list["DscRenewal"]] = relationship(cascade="all, delete-orphan", order_by="DscRenewal.renewed_at")


class DscCustody(UUIDPk, Base):
    __tablename__ = "dsc_custody"
    dsc_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dsc_certificates.id"), nullable=False, index=True)
    custody: Mapped[str] = mapped_column(String(12), nullable=False)
    employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    employee_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    returned_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    remarks: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    recorded_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)


class DscRenewal(UUIDPk, Base):
    __tablename__ = "dsc_renewals"
    dsc_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("dsc_certificates.id"), nullable=False, index=True)
    previous_issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    previous_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    new_issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    new_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    renewed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    renewed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
