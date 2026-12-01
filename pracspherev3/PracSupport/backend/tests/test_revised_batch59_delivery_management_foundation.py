
from __future__ import annotations

from datetime import date

from app.modules.client_delivery_mapping.logic import evaluate_client_delivery_mapping
from app.modules.delivery_blocker_dependency_control.logic import evaluate_blockers_dependencies
from app.modules.delivery_deliverable_registry.logic import evaluate_deliverable
from app.modules.delivery_engagement_governance.logic import evaluate_delivery_engagement
from app.modules.delivery_health_scoring.logic import score_delivery_health
from app.modules.delivery_milestone_control.logic import evaluate_milestone
from app.modules.delivery_ownership_governance.logic import evaluate_delivery_ownership
from app.modules.delivery_program_registry.logic import evaluate_delivery_program
from app.modules.delivery_project_registry.logic import evaluate_delivery_project
from app.modules.delivery_schedule_variance.logic import evaluate_schedule_variance
from app.modules.delivery_stage_management.logic import evaluate_stage_transition
from app.modules.delivery_status_governance.logic import recommend_delivery_status
from app.modules.delivery_work_packages.logic import evaluate_work_package
from app.modules.executive_delivery_dashboard.logic import executive_delivery_summary


def test_batch59_project_never_auto_activates():
    result = evaluate_delivery_project(
        project_key="PRJ-1",
        owner_present=True,
        client_mapped=True,
        planned_start=date(2026, 8, 1),
        planned_end=date(2026, 9, 1),
        stage_present=True,
    )

    assert result["ready"] is True
    assert result["automatic_project_activation"] is False


def test_batch59_program_never_auto_prioritizes():
    result = evaluate_delivery_program(
        project_count=3,
        program_owner_present=True,
        objective_present=True,
        cross_project_dependencies_reviewed=True,
    )

    assert result["ready"] is True
    assert result["automatic_project_prioritization"] is False


def test_batch59_engagement_requires_approval():
    result = evaluate_delivery_engagement(
        client_present=True,
        service_scope_present=True,
        delivery_owner_present=True,
        approval_state="approved",
        start_conditions_met=True,
    )

    assert result["ready"] is True
    assert result["automatic_engagement_activation"] is False


def test_batch59_stage_transition_is_manual():
    result = evaluate_stage_transition(
        current_stage="PLAN",
        target_stage="EXECUTE",
        exit_criteria_met=True,
        approval_state="approved",
        blockers_open=0,
    )

    assert result["allowed"] is True
    assert result["automatic_stage_transition"] is False


def test_batch59_milestone_does_not_auto_move_date():
    result = evaluate_milestone(
        planned_date=date(2026, 8, 10),
        forecast_date=date(2026, 8, 15),
        completion_percent=80,
        acceptance_ready=False,
    )

    assert result["variance_days"] == 5
    assert result["automatic_date_change"] is False


def test_batch59_deliverable_never_auto_accepts():
    result = evaluate_deliverable(
        owner_present=True,
        acceptance_criteria_present=True,
        quality_review_complete=True,
        client_signoff_required=True,
        client_signoff_complete=True,
    )

    assert result["ready_for_acceptance"] is True
    assert result["automatic_deliverable_acceptance"] is False


def test_batch59_work_package_never_auto_completes():
    result = evaluate_work_package(
        total_items=10,
        completed_items=10,
        owner_present=True,
        dependency_blocked=False,
    )

    assert result["complete"] is True
    assert result["automatic_work_package_completion"] is False


def test_batch59_ownership_never_auto_assigns():
    result = evaluate_delivery_ownership(
        primary_owner_present=True,
        backup_owner_present=True,
        escalation_owner_present=True,
        ownership_acknowledged=True,
    )

    assert result["ownership_complete"] is True
    assert result["automatic_owner_assignment"] is False


def test_batch59_client_mapping_is_manual():
    result = evaluate_client_delivery_mapping(
        client_key="CLIENT-1",
        project_key="PRJ-1",
        relationship_validated=True,
        approval_state="approved",
    )

    assert result["valid"] is True
    assert result["automatic_client_project_mapping"] is False


def test_batch59_schedule_variance_never_auto_rebaselines():
    result = evaluate_schedule_variance(
        planned_start=date(2026, 8, 1),
        planned_end=date(2026, 8, 31),
        actual_start=date(2026, 8, 3),
        forecast_end=date(2026, 9, 5),
    )

    assert result["end_variance_days"] == 5
    assert result["automatic_rebaseline"] is False


def test_batch59_delivery_status_requires_human_confirmation():
    result = recommend_delivery_status(
        milestone_at_risk_count=2,
        critical_blocker_count=1,
        overdue_deliverable_count=1,
        customer_escalation_count=0,
    )

    assert result["recommended_status"] in {"AMBER", "RED"}
    assert result["automatic_status_override"] is False


def test_batch59_blockers_dependencies_never_auto_resolve():
    result = evaluate_blockers_dependencies(
        blockers=[
            {
                "severity": "CRITICAL",
                "state": "OPEN",
            }
        ],
        dependencies=[
            {
                "overdue": True,
                "state": "OPEN",
            }
        ],
    )

    assert result["delivery_blocked"] is True
    assert result["automatic_blocker_resolution"] is False


def test_batch59_delivery_health_is_advisory():
    result = score_delivery_health(
        schedule_score=80,
        milestone_score=80,
        deliverable_score=90,
        ownership_score=100,
        customer_score=90,
        blocker_score=80,
    )

    assert result["delivery_health_score"] > 0
    assert result["automatic_delivery_intervention"] is False


def test_batch59_executive_dashboard_is_decision_support():
    result = executive_delivery_summary(
        active_project_count=10,
        red_project_count=1,
        amber_project_count=2,
        slipping_milestone_count=3,
        overdue_deliverable_count=1,
        critical_blocker_count=1,
        overdue_dependency_count=1,
        ownership_gap_count=1,
        client_mapping_gap_count=0,
        customer_escalation_count=1,
    )

    assert result["delivery_attention_index"] > 0
    assert result["decision_support_only"] is True
    assert result["automatic_delivery_action"] is False