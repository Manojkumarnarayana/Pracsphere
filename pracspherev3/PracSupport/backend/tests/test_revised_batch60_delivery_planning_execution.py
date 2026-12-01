
from __future__ import annotations
from datetime import date

from app.modules.delivery_calendars.logic import evaluate_delivery_calendar
from app.modules.delivery_critical_path.logic import analyze_critical_path
from app.modules.delivery_dependency_graphs.logic import evaluate_dependency_graph
from app.modules.delivery_effort_planning.logic import evaluate_effort_plan
from app.modules.delivery_execution_board.logic import summarize_execution_board
from app.modules.delivery_milestone_slippage.logic import score_milestone_slippage
from app.modules.delivery_plan_baselines.logic import build_plan_baseline
from app.modules.delivery_project_plans.logic import evaluate_project_plan
from app.modules.delivery_rebaseline_governance.logic import evaluate_rebaseline_request
from app.modules.delivery_recovery_recommendations.logic import build_delivery_recovery_recommendations
from app.modules.delivery_resource_requirements.logic import evaluate_resource_requirements
from app.modules.delivery_schedule_control.logic import evaluate_schedule_control
from app.modules.delivery_task_sequencing.logic import evaluate_task_sequence
from app.modules.executive_delivery_execution.logic import executive_delivery_execution_summary


def test_batch60_project_plan_is_human_approved():
    result = evaluate_project_plan(
        plan_key="PLAN-1",
        planned_start=date(2026, 8, 1),
        planned_end=date(2026, 9, 1),
        owner_present=True,
        milestones_present=True,
        dependencies_reviewed=True,
    )
    assert result["ready"] is True
    assert result["automatic_plan_activation"] is False


def test_batch60_calendar_never_auto_reschedules():
    milestone = date(2026, 8, 20)
    result = evaluate_delivery_calendar(
        working_days=[],
        blackout_days=[milestone],
        milestone_dates=[milestone],
    )
    assert result["conflict_count"] == 1
    assert result["automatic_calendar_reschedule"] is False


def test_batch60_task_sequence_never_auto_reorders():
    result = evaluate_task_sequence(
        tasks=[
            {"key": "A", "depends_on": []},
            {"key": "B", "depends_on": ["A"]},
        ]
    )
    assert result["sequence_valid"] is True
    assert result["automatic_task_reordering"] is False


def test_batch60_dependency_graph_is_advisory():
    result = evaluate_dependency_graph(
        nodes=[{"key": "A"}, {"key": "B"}],
        edges=[{"source": "A", "target": "B", "state": "BLOCKED"}],
    )
    assert result["blocked_dependency_count"] == 1
    assert result["automatic_dependency_resolution"] is False


def test_batch60_critical_path_never_changes_schedule():
    result = analyze_critical_path(
        tasks=[
            {
                "task_key": "A",
                "duration_days": 10,
                "downstream_count": 3,
                "slack_days": 0,
            }
        ]
    )
    assert len(result["critical_path_candidates"]) == 1
    assert result["automatic_schedule_change"] is False


def test_batch60_resource_requirements_never_auto_staff():
    result = evaluate_resource_requirements(
        requirements=[
            {
                "skill": "React",
                "required_fte": 2,
                "available_fte": 1,
            }
        ]
    )
    assert len(result["uncovered_requirements"]) == 1
    assert result["automatic_staffing_change"] is False


def test_batch60_effort_plan_never_auto_reallocates():
    result = evaluate_effort_plan(
        planned_hours=100,
        consumed_hours=80,
        remaining_estimate_hours=40,
    )
    assert result["effort_at_risk"] is True
    assert result["automatic_effort_reallocation"] is False


def test_batch60_baseline_is_tamper_evident():
    result = build_plan_baseline(
        plan_key="PLAN-1",
        baseline_payload={"version": 1},
    )
    assert len(result["baseline_hash"]) == 64
    assert result["tamper_evident"] is True


def test_batch60_rebaseline_requires_human_approval():
    result = evaluate_rebaseline_request(
        reason_present=True,
        impact_analysis_complete=True,
        customer_impact_reviewed=True,
        approval_state="approved",
        new_baseline_present=True,
    )
    assert result["ready"] is True
    assert result["automatic_rebaseline"] is False


def test_batch60_schedule_control_never_auto_changes_schedule():
    result = evaluate_schedule_control(
        planned_progress_percent=70,
        actual_progress_percent=50,
        forecast_delay_days=5,
        critical_path_delay_days=2,
    )
    assert result["schedule_at_risk"] is True
    assert result["automatic_schedule_change"] is False


def test_batch60_milestone_slippage_never_auto_reschedules():
    result = score_milestone_slippage(
        days_late=5,
        downstream_milestone_count=2,
        customer_commitment=True,
        critical_path_member=True,
    )
    assert result["slippage_risk_score"] > 0
    assert result["automatic_milestone_reschedule"] is False


def test_batch60_execution_board_never_auto_transitions():
    result = summarize_execution_board(
        items=[
            {"state": "IN_PROGRESS"},
            {"state": "BLOCKED"},
        ]
    )
    assert result["total_items"] == 2
    assert result["automatic_state_transition"] is False


def test_batch60_recovery_recommendations_never_auto_execute():
    result = build_delivery_recovery_recommendations(
        risks=[
            {
                "risk_key": "R1",
                "score": 90,
                "recommended_action": "Review critical path",
            }
        ]
    )
    assert result["recommendation_count"] == 1
    assert result["automatic_recovery_execution"] is False


def test_batch60_executive_execution_is_decision_support():
    result = executive_delivery_execution_summary(
        schedule_at_risk_count=1,
        critical_path_risk_count=1,
        milestone_slippage_count=1,
        blocked_work_item_count=1,
        resource_gap_count=1,
        effort_overrun_count=1,
        pending_rebaseline_count=1,
        recovery_recommendation_count=1,
    )
    assert result["delivery_execution_attention_index"] > 0
    assert result["decision_support_only"] is True
    assert result["automatic_delivery_action"] is False