from datetime import date, datetime, timezone

from app.sales.revenue_audit.models import (
    RevenueAuditControlSampleRequest,
    RevenueAuditCoordinationAuditEvent,
    RevenueAuditEngagement,
    RevenueAuditEvidenceRequest,
    RevenueAuditEvidenceSubmission,
    RevenueAuditFinding,
    RevenueAuditManagementResponse,
    RevenueAuditPbcRequest,
    RevenueAuditStatusSnapshot,
    RevenueAuditorQuery,
)
from app.sales.revenue_audit.service import (
    ENGAGEMENT_STATUSES,
    EVIDENCE_REQUEST_STATUSES,
    REQUEST_STATUSES,
    age_days,
    ensure_status,
    is_overdue,
)


def test_revenue_audit_tables():
    assert RevenueAuditEngagement.__tablename__ == "revenue_audit_engagements"
    assert RevenueAuditPbcRequest.__tablename__ == "revenue_audit_pbc_requests"
    assert RevenueAuditEvidenceRequest.__tablename__ == "revenue_audit_evidence_requests"
    assert RevenueAuditEvidenceSubmission.__tablename__ == "revenue_audit_evidence_submissions"
    assert RevenueAuditorQuery.__tablename__ == "revenue_auditor_queries"
    assert RevenueAuditControlSampleRequest.__tablename__ == "revenue_audit_control_sample_requests"
    assert RevenueAuditFinding.__tablename__ == "revenue_audit_findings"
    assert RevenueAuditManagementResponse.__tablename__ == "revenue_audit_management_responses"
    assert RevenueAuditStatusSnapshot.__tablename__ == "revenue_audit_status_snapshots"
    assert RevenueAuditCoordinationAuditEvent.__tablename__ == "revenue_audit_coordination_audit_events"


def test_status_foundations():
    assert "completed" in ENGAGEMENT_STATUSES
    assert "submitted" in REQUEST_STATUSES
    assert "needs-rework" in EVIDENCE_REQUEST_STATUSES

    assert ensure_status(
        "OPEN",
        {"open", "closed"},
        "test",
    ) == "open"


def test_due_date_and_aging_helpers():
    as_of_date = date(2026, 8, 24)

    assert age_days(
        start_date=date(2026, 8, 1),
        as_of_date=as_of_date,
    ) == 23

    assert age_days(
        start_date=datetime(
            2026,
            8,
            20,
            10,
            0,
            tzinfo=timezone.utc,
        ),
        as_of_date=as_of_date,
    ) == 4

    assert is_overdue(
        status="requested",
        due_date=date(2026, 8, 20),
        as_of_date=as_of_date,
    )

    assert not is_overdue(
        status="accepted",
        due_date=date(2026, 8, 20),
        as_of_date=as_of_date,
    )