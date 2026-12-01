from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.modules.change_risk_acceptance.logic import evaluate_change_risk_acceptance
from app.modules.customer_impact_validation.logic import validate_customer_impact
from app.modules.deployment_wave_controls.logic import evaluate_deployment_wave
from app.modules.emergency_change_assurance.logic import evaluate_emergency_change
from app.modules.environment_promotion_gates.logic import evaluate_environment_promotion
from app.modules.executive_release_governance.logic import executive_release_governance_summary
from app.modules.freeze_window_governance.logic import evaluate_freeze_window
from app.modules.post_deployment_validation.logic import validate_post_deployment
from app.modules.release_dependency_sequencing.logic import evaluate_release_sequence
from app.modules.release_evidence_manifests.logic import build_release_manifest
from app.modules.release_health_scoring.logic import score_release_health
from app.modules.release_policy_compliance.logic import evaluate_release_policy_compliance
from app.modules.release_rollback_coordination.logic import evaluate_release_rollback
from app.modules.release_train_governance.logic import evaluate_release_train


def test_batch56_change_risk_acceptance_is_manual():
    result = evaluate_change_risk_acceptance(
        risk_score=85,
        approval_state="approved",
        mitigation_present=True,
        rollback_ready=True,
        customer_review_complete=True,
    )

    assert result["accepted"] is True
    assert result["automatic_risk_acceptance"] is False


def test_batch56_release_train_never_auto_starts():
    result = evaluate_release_train(
        planned_release_count=2,
        approved_release_count=2,
        dependency_conflict_count=0,
        freeze_conflict_count=0,
    )

    assert result["ready"] is True
    assert result["automatic_train_start"] is False


def test_batch56_deployment_wave_no_auto_progression():
    result = evaluate_deployment_wave(
        wave_number=2,
        prior_wave_passed=True,
        approval_state="approved",
        error_rate_percent=1,
        customer_impact_score=20,
    )

    assert result["eligible"] is True
    assert result["automatic_wave_progression"] is False


def test_batch56_environment_promotion_no_auto_promotion():
    result = evaluate_environment_promotion(
        source_validated=True,
        target_ready=True,
        approval_state="approved",
        evidence_complete=True,
        rollback_ready=True,
    )

    assert result["allowed"] is True
    assert result["automatic_promotion"] is False


def test_batch56_release_dependency_sequence_detects_cycle():
    result = evaluate_release_sequence(
        releases=[
            {
                "key": "A",
                "depends_on": [
                    "B",
                ],
            },
            {
                "key": "B",
                "depends_on": [
                    "A",
                ],
            },
        ]
    )

    assert result["sequence_valid"] is False
    assert result["automatic_release_execution"] is False


def test_batch56_freeze_window_no_auto_override():
    now = datetime.now(
        timezone.utc
    )

    result = evaluate_freeze_window(
        requested_at=now,
        freeze_start=now - timedelta(hours=1),
        freeze_end=now + timedelta(hours=1),
        exception_approved=False,
    )

    assert result["allowed"] is False
    assert result["automatic_freeze_override"] is False


def test_batch56_emergency_change_no_auto_execution():
    result = evaluate_emergency_change(
        emergency_reason_present=True,
        approver_present=True,
        rollback_ready=True,
        evidence_capture_enabled=True,
        post_review_scheduled=True,
    )

    assert result["ready"] is True
    assert result["automatic_emergency_approval"] is False
    assert result["automatic_execution"] is False


def test_batch56_release_rollback_is_manual():
    result = evaluate_release_rollback(
        rollback_verified=True,
        owner_present=True,
        approval_state="approved",
        customer_impact_reviewed=True,
        dependency_impact_reviewed=True,
    )

    assert result["ready"] is True
    assert result["automatic_rollback"] is False


def test_batch56_post_deployment_no_auto_rollback():
    result = validate_post_deployment(
        smoke_passed=False,
        health_checks_passed=True,
        error_rate_percent=1,
        latency_regression_percent=2,
        incident_count=0,
    )

    assert result["healthy"] is False
    assert result["automatic_rollback"] is False


def test_batch56_customer_impact_no_auto_contact():
    result = validate_customer_impact(
        impacted_customer_count=25,
        communication_ready=True,
        entitlement_review_complete=True,
        sla_review_complete=True,
        escalation_path_ready=True,
    )

    assert result["valid"] is True
    assert result["automatic_customer_contact"] is False


def test_batch56_release_manifest_is_tamper_evident():
    result = build_release_manifest(
        release_key="REL-1",
        evidence_items=[
            {
                "type": "TEST",
                "value": "PASS",
            }
        ],
    )

    assert len(result["integrity_hash"]) == 64
    assert result["tamper_evident"] is True
    assert result["automatic_release_decision"] is False


def test_batch56_release_policy_no_auto_override():
    result = evaluate_release_policy_compliance(
        required_controls=[
            "APPROVAL",
            "ROLLBACK",
        ],
        satisfied_controls=[
            "APPROVAL",
        ],
        approved_exception_controls=[],
    )

    assert result["compliant"] is False
    assert result["automatic_policy_override"] is False


def test_batch56_release_health_is_advisory():
    result = score_release_health(
        error_rate_percent=2,
        latency_regression_percent=5,
        failed_validation_count=1,
        incident_count=0,
        customer_escalation_count=0,
    )

    assert result["release_health_score"] > 0
    assert result["automatic_release_action"] is False


def test_batch56_executive_release_governance_is_decision_support():
    result = executive_release_governance_summary(
        unaccepted_high_risk_change_count=1,
        blocked_release_train_count=1,
        blocked_wave_count=1,
        blocked_promotion_count=1,
        dependency_sequence_conflict_count=1,
        freeze_exception_count=1,
        emergency_change_gap_count=1,
        rollback_not_ready_count=1,
        failed_post_deployment_validation_count=1,
        customer_impact_validation_gap_count=1,
        release_evidence_gap_count=1,
        release_policy_noncompliance_count=1,
        at_risk_release_count=1,
    )

    assert result["release_governance_attention_index"] > 0
    assert result["decision_support_only"] is True
    assert result["automatic_release_action"] is False