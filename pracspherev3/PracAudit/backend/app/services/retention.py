"""PracAudit retention classes (PLATFORM-CONTRACTS.md contract 13, gap1 P1-09). Periods are cited and UNVERIFIED.

    python -m app.services.retention            # dry run: what is past retention, what is held
    python -m app.services.retention --apply    # delete (needs GOVERNANCE_PURGE_ENABLED=true and PracHub holds)

* Audit engagement file: ICAI Standard on Quality Control (SQC) 1 para 83 and SA 230 para A23: engagement documentation is
  retained for not less than 7 years from the date of the auditor's report. Clock: the last issued deliverable, else the
  sign-off, else the last update of an issued/closed/cancelled engagement.
* Notices (closed or dropped): firm policy 8 years after closure, aligned to the Companies Act 2013 s.128(5) books
  horizon (8 financial years) and the Income-tax Act reassessment window.
* DSC register (expired or revoked certificates, custody and renewals): firm policy 3 years after expiry (Limitation
  Act 1963, 3 years for most suits, covers a custody dispute).
Legal holds come from PracHub (party, engagement, record or whole app). Audit logs are never purged here.
Unverified until a professional signs it off (spec/09).
"""
from __future__ import annotations

import sys
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, object_session

from ..models import (
    CaroResponse, Deliverable, DscCertificate, DscCustody, DscRenewal, Engagement, EngagementProcedure,
    EngagementStatusHistory, Finding, IndependenceDeclaration, Notice, NoticeDocument, NoticeHearing, NoticeReply,
    NoticeStatusHistory, ReviewNote, TaxAuditClause, TeamMember, WorkPaper, WorkPaperDocument,
)
from .governance_engine import RetentionClass, cli

SEVEN_YEARS = 7 * 365 + 2
EIGHT_YEARS = 8 * 365 + 2
THREE_YEARS = 3 * 365 + 1
SQC1 = ("ICAI SQC 1 para 83 / SA 230 para A23: not less than 7 years from the date of the auditor's report; unverified")
NOTICE_POLICY = "Firm policy, 8 years after closure (aligned to Companies Act 2013 s.128(5)); unverified"
DSC_POLICY = "Firm policy, 3 years after expiry (Limitation Act 1963, 3 years); unverified"
ENG_ENDED = {"issued", "closed", "cancelled"}
NOTICE_ENDED = {"closed", "dropped"}


def _d(v) -> date | None:  # noqa: ANN001
    return v.date() if hasattr(v, "date") and callable(v.date) else v


def engagement_basis(e: Engagement) -> date | None:
    if e.status not in ENG_ENDED:
        return None
    db = object_session(e)
    issued = [_d(x) for x in db.scalars(select(Deliverable.issued_at).where(Deliverable.engagement_id == e.id)) if x] if db else []
    if issued:
        return max(issued)
    return _d(e.signed_off_at) or _d(e.updated_at)


def _delete_engagement(db: Session, e: Engagement) -> None:
    wps = select(WorkPaper.id).where(WorkPaper.engagement_id == e.id)
    db.execute(delete(WorkPaperDocument).where(WorkPaperDocument.work_paper_id.in_(wps)))
    db.execute(delete(ReviewNote).where(ReviewNote.work_paper_id.in_(wps)))
    db.execute(delete(WorkPaper).where(WorkPaper.engagement_id == e.id))
    for model in (EngagementProcedure, EngagementStatusHistory, TeamMember, IndependenceDeclaration, CaroResponse,
                  TaxAuditClause, Finding, Deliverable):
        db.execute(delete(model).where(model.engagement_id == e.id))
    db.delete(e)


def _delete_notice(db: Session, n: Notice) -> None:
    for model in (NoticeStatusHistory, NoticeHearing, NoticeReply, NoticeDocument):
        db.execute(delete(model).where(model.notice_id == n.id))
    db.delete(n)


def dsc_basis(c: DscCertificate) -> date | None:
    if c.status == "revoked":
        return _d(c.updated_at)
    if c.expiry_date and c.expiry_date < date.today():
        return c.expiry_date
    return None


def _delete_dsc(db: Session, c: DscCertificate) -> None:
    for model in (DscCustody, DscRenewal):
        db.execute(delete(model).where(model.dsc_id == c.id))
    db.delete(c)


def classes() -> list[RetentionClass]:
    return [
        RetentionClass(key="audit_engagement_files", label="Audit engagement files (issued, closed or cancelled)",
                       entity="engagement", model=Engagement, record_type="engagement", basis=engagement_basis,
                       basis_text="last deliverable issued, else sign-off, else last update",
                       period_days=SEVEN_YEARS, period_text="7 years", source=SQC1, party_of=lambda e: [e.party_id],
                       delete=_delete_engagement),
        RetentionClass(key="notices_closed", label="Notices closed or dropped", entity="notice", model=Notice,
                       record_type="notice",
                       basis=lambda n: _d(n.updated_at) if n.status in NOTICE_ENDED else None,
                       basis_text="closed or dropped (last update)", period_days=EIGHT_YEARS, period_text="8 years",
                       source=NOTICE_POLICY, party_of=lambda n: [n.party_id], delete=_delete_notice),
        RetentionClass(key="dsc_expired", label="DSC register: expired or revoked certificates", entity="dsc_certificate",
                       model=DscCertificate, record_type="dsc_certificate", basis=dsc_basis,
                       basis_text="expiry date, or revocation (last update)", period_days=THREE_YEARS,
                       period_text="3 years", source=DSC_POLICY,
                       party_of=lambda c: [p for p in (c.holder_party_id, c.organisation_party_id) if p],
                       delete=_delete_dsc),
    ]


if __name__ == "__main__":  # pragma: no cover
    sys.exit(cli(classes))
