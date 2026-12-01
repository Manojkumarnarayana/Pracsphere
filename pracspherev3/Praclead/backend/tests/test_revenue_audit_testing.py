from app.sales.revenue_audit_testing.models import (
    RevenueAuditExceptionEvaluation,
    RevenueAuditPopulationCompletenessProfile,
    RevenueAuditProcedureException,
    RevenueAuditProjectionAssessment,
    RevenueAuditSampleSelection,
    RevenueAuditSamplingPlan,
    RevenueAuditTestingAuditEvent,
    RevenueAuditTestingConclusionSupport,
    RevenueAuditTestingCoverageSnapshot,
    RevenueAuditTestPopulation,
    RevenueAuditTestResult,
)
from app.sales.revenue_audit_testing.service import (
    completeness_band,
    completeness_score,
    safe_rate,
)


def test_revenue_audit_testing_tables():
    assert RevenueAuditTestPopulation.__tablename__ == "revenue_audit_test_populations"
    assert RevenueAuditPopulationCompletenessProfile.__tablename__ == "revenue_audit_population_completeness_profiles"
    assert RevenueAuditSamplingPlan.__tablename__ == "revenue_audit_sampling_plans"
    assert RevenueAuditSampleSelection.__tablename__ == "revenue_audit_sample_selections"
    assert RevenueAuditTestResult.__tablename__ == "revenue_audit_test_results"
    assert RevenueAuditProcedureException.__tablename__ == "revenue_audit_procedure_exceptions"
    assert RevenueAuditExceptionEvaluation.__tablename__ == "revenue_audit_exception_evaluations"
    assert RevenueAuditProjectionAssessment.__tablename__ == "revenue_audit_projection_assessments"
    assert RevenueAuditTestingCoverageSnapshot.__tablename__ == "revenue_audit_testing_coverage_snapshots"
    assert RevenueAuditTestingConclusionSupport.__tablename__ == "revenue_audit_testing_conclusion_support"
    assert RevenueAuditTestingAuditEvent.__tablename__ == "revenue_audit_testing_audit_events"


def test_completeness_score_and_band():
    score = completeness_score(
        record_count_reconciled=True,
        value_reconciled=True,
        period_coverage_confirmed=True,
        duplicate_check_completed=True,
        source_control_confirmed=False,
    )

    assert score == 80
    assert completeness_band(score) == "adequate"
    assert completeness_band(100) == "complete"
    assert float(safe_rate(5, 10)) == 50.0