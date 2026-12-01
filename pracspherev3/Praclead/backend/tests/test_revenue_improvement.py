from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.sales.revenue_improvement.models import (
    RevenueAuditIssue,
    RevenueAuditIssueDependency,
    RevenueContinuousImprovementAuditEvent,
    RevenueContinuousImprovementBacklogItem,
    RevenueControlChangeEffectivenessReview,
    RevenueControlRedesignProposal,
    RevenueIssueActionClassification,
    RevenueIssueClosureTrendSnapshot,
    RevenueIssueOwnershipRule,
    RevenuePreventiveControlAction,
    RevenueRecurrencePreventionAssessment,
)
from app.sales.revenue_improvement.service import (
    backlog_priority_band,
    backlog_priority_score,
    priority_from_severity,
)


def test_revenue_improvement_tables():
    assert RevenueAuditIssue.__tablename__ == "revenue_audit_issues"
    assert RevenueIssueOwnershipRule.__tablename__ == "revenue_issue_ownership_rules"
    assert RevenueIssueActionClassification.__tablename__ == "revenue_issue_action_classifications"
    assert RevenueControlRedesignProposal.__tablename__ == "revenue_control_redesign_proposals"
    assert RevenuePreventiveControlAction.__tablename__ == "revenue_preventive_control_actions"
    assert RevenueRecurrencePreventionAssessment.__tablename__ == "revenue_recurrence_prevention_assessments"
    assert RevenueAuditIssueDependency.__tablename__ == "revenue_audit_issue_dependencies"
    assert RevenueContinuousImprovementBacklogItem.__tablename__ == "revenue_continuous_improvement_backlog"
    assert RevenueControlChangeEffectivenessReview.__tablename__ == "revenue_control_change_effectiveness_reviews"
    assert RevenueIssueClosureTrendSnapshot.__tablename__ == "revenue_issue_closure_trend_snapshots"
    assert RevenueContinuousImprovementAuditEvent.__tablename__ == "revenue_continuous_improvement_audit_events"


def test_priority_helpers():
    assert priority_from_severity("critical", "low") == "critical"
    assert priority_from_severity(None, "high") == "high"
    assert priority_from_severity(None, "warning") == "medium"

    score = backlog_priority_score(
        90,
        90,
        80,
        20,
    )

    assert score >= 80
    assert backlog_priority_band(score) == "p1"
    assert backlog_priority_band(70) == "p2"
    assert backlog_priority_band(50) == "p3"
    assert backlog_priority_band(20) == "p4"