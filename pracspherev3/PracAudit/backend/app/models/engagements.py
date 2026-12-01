"""Audit engagements (spec 03): auditors, appointments, programs, engagements, team, independence, procedures,
work papers, review notes, CARO, Form 3CD, findings, deliverables."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, false as sa_false, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base, utcnow
from .base import Tenanted, Timestamps, UTCDateTime, UUIDPk

AUDIT_TYPES = ["statutory", "tax_audit", "internal", "secretarial", "cost", "stock", "concurrent", "bank_branch", "other"]
OPINIONS = ["unmodified", "qualified", "adverse", "disclaimer"]
ENG_STATUSES = ["planning", "fieldwork", "review", "signed_off", "issued", "closed", "on_hold", "cancelled"]
TEAM_ROLES = ["partner", "manager", "senior", "article", "eqcr"]
WP_STATUSES = ["draft", "prepared", "reviewed", "cleared"]
FINDING_STATUSES = ["open", "management_responded", "resolved", "closed", "carried_forward"]
REPORT_INCLUSION = ["none", "management_letter", "qualification", "emphasis", "caro"]
DELIVERABLE_TYPES = ["audit_report", "management_letter", "tax_audit_report", "caro_annexure", "certificate", "secretarial_report", "other"]
UDIN_DELIVERABLES = {"audit_report", "tax_audit_report", "certificate"}


class Auditor(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "auditors"
    kind: Mapped[str] = mapped_column(String(12), nullable=False)  # firm|individual
    party_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # external auditor's PracHub party; null = own firm
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    frn: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    membership_no: Mapped[str] = mapped_column(String(10), default="", nullable=False)
    cop_no: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    peer_review_cert_no: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    own_firm: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contacts: Mapped[list["AuditorContact"]] = relationship(cascade="all, delete-orphan", order_by="AuditorContact.name")


class AuditorContact(UUIDPk, Base):
    __tablename__ = "auditor_contacts"
    auditor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auditors.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(254), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(20), default="", nullable=False)


class Appointment(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "appointments"
    auditee_party_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    auditor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("auditors.id"), nullable=False)
    audit_type: Mapped[str] = mapped_column(String(20), default="statutory", nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(20), nullable=False)  # first|agm|casual_vacancy|reappointment
    appointing_authority: Mapped[str] = mapped_column(String(20), default="members", nullable=False)  # board|members|cag
    incorporation_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # trigger for a first appointment
    vacancy_date: Mapped[date | None] = mapped_column(Date, nullable=True)  # trigger for a casual vacancy
    board_meeting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    general_meeting_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fy_from: Mapped[str] = mapped_column(String(7), default="", nullable=False)  # 2026-27
    fy_to: Mapped[str] = mapped_column(String(7), default="", nullable=False)
    appointed_until_agm_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    term_no: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    consecutive_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # years this auditor has audited, incl. this one
    consent_received_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    eligibility_received_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    consent_document_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    eligibility_document_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="proposed", nullable=False)
    filing_form: Mapped[str] = mapped_column(String(6), default="ADT-1", nullable=False)
    filing_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)  # pending|filed|not_required
    filing_srn: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    pracroc_filing_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    draft_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    auditor: Mapped[Auditor] = relationship(lazy="joined")


class ProgramTemplate(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "program_templates"
    audit_type: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="draft", nullable=False)  # draft|active|retired
    # gap1 P2-04: built-in programmes shipped with the app (seeded per firm); a newer built-in revision becomes a draft version
    builtin_key: Mapped[str] = mapped_column(String(40), default="", server_default="", nullable=False)
    builtin_revision: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    standards_note: Mapped[str] = mapped_column(String(500), default="", server_default="", nullable=False)
    areas: Mapped[list["ProgramArea"]] = relationship(cascade="all, delete-orphan", order_by="ProgramArea.sort_order")

    __table_args__ = (UniqueConstraint("tenant_id", "audit_type", "name", "version", name="uq_program_version"),)


class ProgramArea(UUIDPk, Base):
    __tablename__ = "program_areas"
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("program_templates.id"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    procedures: Mapped[list["ProgramProcedure"]] = relationship(cascade="all, delete-orphan", order_by="ProgramProcedure.sort_order")


class ProgramProcedure(UUIDPk, Base):
    __tablename__ = "program_procedures"
    area_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("program_areas.id"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    objective: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    procedure_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sa_reference: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    assertion: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    sample_guidance: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # gap1 P2-04: what the procedure needs as evidence, what it reports into (e.g. "CARO 3(ii)(a)", "3CD 34") and sampling
    required_evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    reporting_items: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sampling_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false(), nullable=False)


class Engagement(UUIDPk, Tenanted, Timestamps, Base):
    __tablename__ = "engagements"
    audit_reference: Mapped[str] = mapped_column(String(40), nullable=False)
    party_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    audit_type: Mapped[str] = mapped_column(String(20), nullable=False)
    financial_year: Mapped[str] = mapped_column(String(7), nullable=False)
    engagement_partner_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    engagement_partner_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    audit_manager_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    audit_manager_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="planning", nullable=False, index=True)
    opinion_type: Mapped[str] = mapped_column(String(12), default="", nullable=False)
    caro_applicable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    caro_confirmed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    tax_audit_form: Mapped[str] = mapped_column(String(4), default="", nullable=False)  # 3CA|3CB|""
    planned_fieldwork_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_completion: Mapped[date | None] = mapped_column(Date, nullable=True)
    report_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    budget_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    representation_received_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # SA 580
    representation_document_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    eqcr_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    eqcr_cleared_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    eqcr_cleared_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    signed_off_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    signed_off_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    udin: Mapped[str] = mapped_column(String(18), default="", nullable=False)
    sign_place: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    reopened_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    carried_forward_from_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    program_template_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    program_version: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (UniqueConstraint("tenant_id", "audit_reference", name="uq_audit_reference"),)


class EngagementStatusHistory(UUIDPk, Base):
    __tablename__ = "engagement_status_history"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    from_status: Mapped[str] = mapped_column(String(12), default="", nullable=False)
    to_status: Mapped[str] = mapped_column(String(12), nullable=False)
    changed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class TeamMember(UUIDPk, Base):
    __tablename__ = "engagement_team"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(String(64), nullable=False)
    employee_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    pracauth_user_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # links the member to a sign-in
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    assigned_areas: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    access: Mapped[str] = mapped_column(String(8), default="edit", nullable=False)  # edit|review|read

    __table_args__ = (UniqueConstraint("engagement_id", "employee_id", name="uq_team_member"),)


class IndependenceDeclaration(UUIDPk, Base):
    __tablename__ = "independence_declarations"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(String(64), nullable=False)
    declared_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    declaration_text_version: Mapped[str] = mapped_column(String(20), default="v1", nullable=False)
    conflicts_disclosed: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recorded_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    __table_args__ = (UniqueConstraint("engagement_id", "employee_id", name="uq_independence"),)


class EngagementProcedure(UUIDPk, Base):
    __tablename__ = "engagement_procedures"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    area_code: Mapped[str] = mapped_column(String(20), nullable=False)
    area_name: Mapped[str] = mapped_column(String(150), default="", nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    objective: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    procedure_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sa_reference: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    assertion: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    removed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # tailored out of this engagement
    # gap1 P2-04: the procedure is a checklist item: done with its own evidence, then reviewed by someone else
    required_evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    reporting_items: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    sampling_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false(), nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="open", server_default="open", nullable=False)  # open|done
    conclusion: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    done_by: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    done_by_user_id: Mapped[str] = mapped_column(String(64), default="", server_default="", nullable=False)
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(200), default="", server_default="", nullable=False)
    reviewed_by_user_id: Mapped[str] = mapped_column(String(64), default="", server_default="", nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class WorkPaper(UUIDPk, Timestamps, Base):
    __tablename__ = "work_papers"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    procedure_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("engagement_procedures.id"), nullable=True)
    ref_code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    preparer_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    preparer_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    prepared_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    reviewer_employee_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="draft", nullable=False)
    conclusion: Mapped[str] = mapped_column(Text, default="", nullable=False)  # sanitised HTML
    xref_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # other work papers (ids)
    permanent_file: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # carried forward each year
    documents: Mapped[list["WorkPaperDocument"]] = relationship(cascade="all, delete-orphan", order_by="WorkPaperDocument.title")


class WorkPaperDocument(UUIDPk, Base):
    __tablename__ = "work_paper_documents"
    work_paper_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("work_papers.id"), nullable=False, index=True)
    vault_document_id: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_role: Mapped[str] = mapped_column(String(12), default="working", nullable=False)  # source|working|conclusion
    title: Mapped[str] = mapped_column(String(200), default="", nullable=False)


class ReviewNote(UUIDPk, Base):
    __tablename__ = "review_notes"
    work_paper_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("work_papers.id"), nullable=False, index=True)
    raised_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    raised_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    cleared_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    cleared_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    clearance_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    closed_by: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(8), default="open", nullable=False)  # open|cleared|closed


class CaroResponse(UUIDPk, Base):
    __tablename__ = "caro_responses"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    clause: Mapped[str] = mapped_column(String(12), nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    applicability: Mapped[str] = mapped_column(String(30), default="applicable", nullable=False)
    response: Mapped[str] = mapped_column(Text, default="", nullable=False)
    remark: Mapped[str] = mapped_column(Text, default="", nullable=False)
    work_paper_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    __table_args__ = (UniqueConstraint("engagement_id", "clause", name="uq_caro_clause"),)


class TaxAuditClause(UUIDPk, Base):
    __tablename__ = "tax_audit_clauses"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    form_3cd_clause: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(12), default="pending", nullable=False)  # pending|done|not_applicable
    reporting_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    work_paper_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    __table_args__ = (UniqueConstraint("engagement_id", "form_3cd_clause", name="uq_3cd_clause"),)


class Finding(UUIDPk, Timestamps, Base):
    __tablename__ = "findings"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    work_paper_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    finding_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    condition: Mapped[str] = mapped_column(Text, default="", nullable=False)
    criteria: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cause: Mapped[str] = mapped_column(Text, default="", nullable=False)
    effect: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recommendation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    risk_rating: Mapped[str] = mapped_column(String(8), default="medium", nullable=False)
    management_response: Mapped[str] = mapped_column(Text, default="", nullable=False)
    owner_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(22), default="open", nullable=False)
    report_inclusion: Mapped[str] = mapped_column(String(20), default="none", nullable=False)
    accepted_by_partner: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    accepted_by_partner_reason: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    carried_forward_from_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    __table_args__ = (UniqueConstraint("engagement_id", "finding_number", name="uq_finding_number"),)


class Deliverable(UUIDPk, Timestamps, Base):
    __tablename__ = "deliverables"
    engagement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("engagements.id"), nullable=False, index=True)
    deliverable_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(14), default="draft", nullable=False)  # draft|issued|acknowledged
    delivery_method: Mapped[str] = mapped_column(String(8), default="email", nullable=False)  # email|portal|hand
    vault_document_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    udin: Mapped[str] = mapped_column(String(18), default="", nullable=False)
    issued_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    acknowledged_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    client_visible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
