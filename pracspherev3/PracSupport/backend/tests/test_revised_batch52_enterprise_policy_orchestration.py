from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.modules.ai_policy_evaluation_traces.logic import build_policy_trace
from app.modules.approval_matrix_governance.logic import evaluate_approval_matrix
from app.modules.change_policy_composition.logic import compose_change_policy
from app.modules.control_effectiveness_scoring.logic import score_control_effectiveness
from app.modules.customer_entitlement_policy_gates.logic import evaluate_entitlement_gate
from app.modules.evidence_retention_governance.logic import retention_decision
from app.modules.executive_policy_compliance.logic import executive_policy_summary
from app.modules.policy_conflict_detection.logic import detect_policy_conflicts
from app.modules.policy_exception_waivers.logic import evaluate_waiver
from app.modules.policy_inheritance_governance.logic import resolve_policy_inheritance
from app.modules.policy_version_rollout.logic import evaluate_policy_rollout
from app.modules.provider_policy_composition.logic import compose_provider_policy
from app.modules.service_ownership_enforcement.logic import enforce_service_ownership


def test_batch52_policy_inheritance_blocks_protected_override():
    result = resolve_policy_inheritance(
        parent_policy={
            "approval_required": True,
            "timeout": 10,
        },
        child_policy={
            "approval_required": False,
            "timeout": 20,
        },
        protected_fields=[
            "approval_required",
        ],
    )

    assert result["resolved_policy"]["approval_required"] is True
    assert "approval_required" in result["blocked_overrides"]
    assert result["automatic_parent_override"] is False


def test_batch52_policy_rollout_never_auto_rolls_out():
    result = evaluate_policy_rollout(
        target_percent=25,
        approval_state="approved",
        validation_passed=True,
        rollback_ready=True,
    )

    assert result["eligible"] is True
    assert result["automatic_rollout"] is False
    assert result["automatic_rollback"] is False


def test_batch52_waiver_requires_governance():
    result = evaluate_waiver(
        approval_state="approved",
        expires_at=datetime.now(
            timezone.utc
        ) + timedelta(days=1),
        compensating_control_present=True,
        justification="Temporary operational exception",
    )

    assert result["active"] is True
    assert result["automatic_waiver"] is False
    assert result["expiry_enforced"] is True


def test_batch52_policy_conflict_requires_human_resolution():
    result = detect_policy_conflicts(
        policies=[
            {
                "key": "P1",
                "rules": {
                    "approval_required": True,
                },
            },
            {
                "key": "P2",
                "rules": {
                    "approval_required": False,
                },
            },
        ]
    )

    assert result["conflict_count"] == 1
    assert result["automatic_conflict_resolution"] is False


def test_batch52_approval_matrix_requires_roles_and_quorum():
    result = evaluate_approval_matrix(
        required_roles=[
            "SERVICE_OWNER",
            "CHANGE_MANAGER",
        ],
        approvals=[
            {
                "role": "SERVICE_OWNER",
                "decision": "approved",
            },
            {
                "role": "CHANGE_MANAGER",
                "decision": "approved",
            },
        ],
        quorum=2,
    )

    assert result["approved"] is True
    assert result["automatic_approval"] is False


def test_batch52_service_ownership_no_auto_assignment():
    result = enforce_service_ownership(
        service_key="SVC-1",
        owner_id=None,
        backup_owner_id="USER-2",
        action_requires_owner=True,
    )

    assert result["allowed"] is False
    assert result["automatic_owner_assignment"] is False


def test_batch52_change_policy_preserves_restrictive_flags():
    result = compose_change_policy(
        base_rules={
            "approval_required": True,
        },
        service_rules={
            "change_window_required": True,
        },
        risk_rules={
            "rollback_required": True,
        },
    )

    assert result["composed_policy"]["approval_required"] is True
    assert result["composed_policy"]["change_window_required"] is True
    assert result["composed_policy"]["rollback_required"] is True
    assert result["automatic_change_execution"] is False


def test_batch52_entitlement_gate_no_auto_override():
    result = evaluate_entitlement_gate(
        entitlement_active=False,
        requested_capability="PREMIUM-SUPPORT",
        allowed_capabilities=[
            "PREMIUM-SUPPORT",
        ],
        override_approved=False,
    )

    assert result["allowed"] is False
    assert result["automatic_entitlement_override"] is False


def test_batch52_provider_policy_no_auto_action():
    result = compose_provider_policy(
        provider_risk_score=80,
        alternate_ready=True,
        customer_reviewed=True,
        approval_state="approved",
        maintenance_window_open=True,
    )

    assert result["eligible"] is True
    assert result["automatic_provider_action"] is False


def test_batch52_policy_trace_blocks_opacity():
    result = build_policy_trace(
        policy_key="POL-1",
        evaluated_rules=[
            {
                "rule_key": "R1",
                "matched": True,
                "reason": "Risk threshold met",
            }
        ],
        final_decision="REVIEW",
    )

    assert result["trace_complete"] is True
    assert result["opaque_policy_decision_allowed"] is False


def test_batch52_evidence_retention_never_auto_deletes():
    result = retention_decision(
        created_at=datetime.now(
            timezone.utc
        ) - timedelta(days=100),
        retention_days=30,
        legal_hold=False,
        evidence_class="OPERATIONAL",
    )

    assert result["deletable"] is True
    assert result["automatic_deletion"] is False


def test_batch52_control_effectiveness_no_auto_change():
    result = score_control_effectiveness(
        test_pass_rate_percent=90,
        exception_rate_percent=10,
        detection_coverage_percent=80,
        remediation_timeliness_percent=85,
    )

    assert result["control_effectiveness_score"] > 0
    assert result["automatic_control_change"] is False


def test_batch52_executive_compliance_is_decision_support():
    result = executive_policy_summary(
        conflicting_policy_count=2,
        active_waiver_count=1,
        weak_control_count=2,
        ownership_gap_count=1,
        pending_approval_count=3,
        entitlement_gate_failure_count=1,
    )

    assert result["policy_compliance_attention_index"] > 0
    assert result["decision_support_only"] is True
    assert result["automatic_policy_mutation"] is False