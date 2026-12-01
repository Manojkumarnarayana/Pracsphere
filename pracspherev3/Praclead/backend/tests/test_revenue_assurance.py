from types import SimpleNamespace
from uuid import uuid4

from app.sales.revenue_assurance.models import (
    RevenueAssuranceAuditEvent,
    RevenueAssurancePack,
    RevenueControlCoverageMap,
    RevenueControlEffectivenessSnapshot,
    RevenueEvidenceCompletenessSnapshot,
    RevenueManagementAttestation,
    RevenueOwnerResponsivenessSnapshot,
    RevenueRemediationEffectivenessSnapshot,
    RevenueRepeatExceptionAnalysis,
    RevenueRulePerformanceSnapshot,
    RevenueSlaPerformanceSnapshot,
)
from app.sales.revenue_assurance.service import (
    clamp_pct,
    effectiveness_status,
    owner_status,
    parse_control_run_id,
    safe_rate,
)


def test_revenue_assurance_tables():
    assert RevenueControlEffectivenessSnapshot.__tablename__ == "revenue_control_effectiveness_snapshots"
    assert RevenueRulePerformanceSnapshot.__tablename__ == "revenue_rule_performance_snapshots"
    assert RevenueRepeatExceptionAnalysis.__tablename__ == "revenue_repeat_exception_analyses"
    assert RevenueRemediationEffectivenessSnapshot.__tablename__ == "revenue_remediation_effectiveness_snapshots"
    assert RevenueSlaPerformanceSnapshot.__tablename__ == "revenue_sla_performance_snapshots"
    assert RevenueOwnerResponsivenessSnapshot.__tablename__ == "revenue_owner_responsiveness_snapshots"
    assert RevenueControlCoverageMap.__tablename__ == "revenue_control_coverage_maps"
    assert RevenueEvidenceCompletenessSnapshot.__tablename__ == "revenue_evidence_completeness_snapshots"
    assert RevenueManagementAttestation.__tablename__ == "revenue_management_attestations"
    assert RevenueAssurancePack.__tablename__ == "revenue_assurance_packs"
    assert RevenueAssuranceAuditEvent.__tablename__ == "revenue_assurance_audit_events"


def test_assurance_score_helpers():
    assert safe_rate(9, 10) == 90
    assert safe_rate(0, 0) == 100
    assert clamp_pct(120) == 100
    assert clamp_pct(-10) == 0

    assert effectiveness_status(95) == "effective"
    assert effectiveness_status(80) == "mostly-effective"
    assert effectiveness_status(65) == "needs-improvement"
    assert effectiveness_status(40) == "ineffective"

    assert owner_status(95) == "responsive"
    assert owner_status(80) == "watch"
    assert owner_status(65) == "slow"
    assert owner_status(40) == "unresponsive"


def test_control_run_observation_parser():
    run_id = uuid4()

    evidence = SimpleNamespace(
        evidence_type="control-run-observation",
        note=f"Observed by control run {run_id}.",
    )

    assert parse_control_run_id(evidence) == run_id

    manual = SimpleNamespace(
        evidence_type="manual-evidence",
        note=f"Observed by control run {run_id}.",
    )

    assert parse_control_run_id(manual) is None