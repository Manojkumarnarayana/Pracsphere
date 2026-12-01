from app.sales.revenue_audit_planning.models import (
    RevenueAnnualAuditPlan,
    RevenueAuditableEntity,
    RevenueAuditCoverageGapSnapshot,
    RevenueAuditCoverageSchedule,
    RevenueAuditPlanItem,
    RevenueAuditPlanningAuditEvent,
    RevenueAuditPrioritySnapshot,
    RevenueAuditResourceCapacity,
    RevenueAuditRiskAssessment,
    RevenueAuditUniverse,
    RevenueControlRelianceProfile,
    RevenueRiskScopeRecommendation,
)
from app.sales.revenue_audit_planning.service import (
    audit_priority_score,
    inherent_risk_score,
    priority_band,
    reliance_band,
    reliance_score,
    residual_risk_score,
)


def test_revenue_audit_planning_tables():
    assert RevenueAuditUniverse.__tablename__ == "revenue_audit_universes"
    assert RevenueAuditableEntity.__tablename__ == "revenue_auditable_entities"
    assert RevenueControlRelianceProfile.__tablename__ == "revenue_control_reliance_profiles"
    assert RevenueAuditRiskAssessment.__tablename__ == "revenue_audit_risk_assessments"
    assert RevenueAuditPrioritySnapshot.__tablename__ == "revenue_audit_priority_snapshots"
    assert RevenueAnnualAuditPlan.__tablename__ == "revenue_annual_audit_plans"
    assert RevenueAuditPlanItem.__tablename__ == "revenue_audit_plan_items"
    assert RevenueAuditCoverageSchedule.__tablename__ == "revenue_audit_coverage_schedules"
    assert RevenueAuditResourceCapacity.__tablename__ == "revenue_audit_resource_capacities"
    assert RevenueRiskScopeRecommendation.__tablename__ == "revenue_risk_scope_recommendations"
    assert RevenueAuditCoverageGapSnapshot.__tablename__ == "revenue_audit_coverage_gap_snapshots"
    assert RevenueAuditPlanningAuditEvent.__tablename__ == "revenue_audit_planning_audit_events"


def test_risk_and_priority_calculations():
    inherent = inherent_risk_score(
        80,
        70,
        60,
        50,
    )

    assert inherent == 70

    reliance = reliance_score(
        80,
        80,
        80,
        0,
    )

    assert reliance == 80
    assert reliance_band(reliance) == "strong"

    residual = residual_risk_score(
        inherent,
        reliance,
    )

    assert residual == 31

    priority = audit_priority_score(
        80,
        90,
        60,
        70,
    )

    assert priority == 79
    assert priority_band(priority) == "p2"