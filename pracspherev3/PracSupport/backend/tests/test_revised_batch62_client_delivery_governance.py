from __future__ import annotations

from app.modules.client_approvals.logic import evaluate as evaluate_approval
from app.modules.client_commitments.logic import evaluate as evaluate_commitment
from app.modules.client_dependencies.logic import evaluate as evaluate_dependencies
from app.modules.client_delivery_plans.logic import evaluate as evaluate_plan
from app.modules.client_delivery_scorecards.logic import evaluate as evaluate_scorecard
from app.modules.client_escalations.logic import evaluate as evaluate_escalations
from app.modules.client_signoffs.logic import evaluate as evaluate_signoff
from app.modules.deliverable_acceptance.logic import evaluate as evaluate_acceptance
from app.modules.executive_account_delivery.logic import evaluate as evaluate_executive
from app.modules.governance_meetings.logic import evaluate as evaluate_governance
from app.modules.meeting_action_items.logic import evaluate as evaluate_actions
from app.modules.pending_client_actions.logic import evaluate as evaluate_pending_actions


def test_batch62_client_delivery_plan_readiness():
    result = evaluate_plan(
        owner_present=True,
        client_owner_present=True,
        dates_valid=True,
        commitments_defined=True,
        milestones_defined=True,
        dependencies_reviewed=True,
        governance_cadence_defined=True,
    )

    assert result["readiness_score"] == 100
    assert result["ready_for_client_governance"] is True
    assert result["automatic_plan_activation"] is False


def test_batch62_commitment_risk():
    result = evaluate_commitment(
        days_until_due=-3,
        completion_percent=70,
        blocking_dependency_count=1,
        customer_impact=True,
        owner_present=True,
    )

    assert result["commitment_status"] == "OVERDUE"
    assert result["commitment_risk_score"] > 0
    assert result["automatic_commitment_change"] is False


def test_batch62_deliverable_acceptance_is_human_governed():
    result = evaluate_acceptance(
        criteria_total=5,
        criteria_passed=5,
        qa_complete=True,
        evidence_complete=True,
        open_defect_count=0,
        client_decision="pending",
    )

    assert result["internally_ready_for_acceptance"] is True
    assert result["accepted"] is False
    assert result["automatic_client_acceptance"] is False
    assert result["human_client_decision_required"] is True


def test_batch62_client_approval_escalation_is_recommendation_only():
    result = evaluate_approval(
        age_days=8,
        days_until_due=-4,
        approval_state="pending",
        customer_impact=True,
        escalation_threshold_days=3,
    )

    assert result["escalation_recommended"] is True
    assert result["automatic_approval"] is False
    assert result["automatic_escalation"] is False


def test_batch62_signoff_requires_human_decision():
    result = evaluate_signoff(
        evidence_complete=True,
        approval_complete=True,
        acceptance_complete=True,
        open_issue_count=0,
        signoff_state="pending",
    )

    assert result["signoff_ready"] is True
    assert result["completed"] is False
    assert result["automatic_signoff"] is False
    assert result["human_signoff_required"] is True


def test_batch62_pending_client_actions():
    result = evaluate_pending_actions(
        actions=[
            {
                "action_key": "A1",
                "priority": "high",
                "age_days": 10,
                "overdue_days": 3,
                "blocks_delivery": True,
            },
            {
                "action_key": "A2",
                "priority": "low",
                "age_days": 2,
                "overdue_days": 0,
                "blocks_delivery": False,
            },
        ],
    )

    assert result["pending_action_count"] == 2
    assert result["overdue_action_count"] == 1
    assert result["delivery_blocking_action_count"] == 1
    assert result["automatic_action_closure"] is False


def test_batch62_client_dependency_risk():
    result = evaluate_dependencies(
        dependencies=[
            {
                "dependency_key": "D1",
                "age_days": 20,
                "overdue_days": 5,
                "critical": True,
                "state": "open",
            }
        ],
    )

    assert result["critical_unresolved_count"] == 1
    assert result["automatic_dependency_resolution"] is False


def test_batch62_client_escalation_summary():
    result = evaluate_escalations(
        escalations=[
            {
                "escalation_key": "E1",
                "severity": "critical",
                "age_days": 5,
                "unresolved": True,
                "executive_visibility": True,
            }
        ],
    )

    assert result["unresolved_count"] == 1
    assert result["executive_visibility_count"] == 1
    assert result["automatic_escalation_resolution"] is False


def test_batch62_governance_meeting_health():
    result = evaluate_governance(
        planned_cadence_days=7,
        days_since_last_meeting=12,
        attendee_count=3,
        required_attendee_count=4,
        mom_published=False,
        open_action_count=5,
    )

    assert result["cadence_overdue_days"] == 5
    assert result["quorum_met"] is False
    assert result["governance_health_score"] < 100
    assert result["automatic_meeting_creation"] is False


def test_batch62_meeting_action_items():
    result = evaluate_actions(
        actions=[
            {
                "action_key": "M1",
                "state": "open",
                "age_days": 8,
                "overdue_days": 2,
                "client_owned": True,
                "blocks_delivery": True,
            },
            {
                "action_key": "M2",
                "state": "done",
                "age_days": 3,
                "overdue_days": 0,
                "client_owned": False,
                "blocks_delivery": False,
            },
        ],
    )

    assert result["open_action_count"] == 1
    assert result["delivery_blocking_action_count"] == 1
    assert result["completion_percent"] == 50
    assert result["automatic_action_closure"] is False


def test_batch62_client_delivery_scorecard():
    result = evaluate_scorecard(
        delivery_health_score=80,
        commitment_health_score=70,
        acceptance_health_score=90,
        action_health_score=70,
        dependency_health_score=65,
        escalation_health_score=80,
        governance_health_score=75,
    )

    assert 0 <= result["client_delivery_score"] <= 100
    assert result["rag"] in {"GREEN", "AMBER", "RED"}
    assert result["decision_support_only"] is True
    assert result["automatic_client_action"] is False


def test_batch62_executive_account_delivery():
    result = evaluate_executive(
        accounts=[
            {
                "client_key": "C1",
                "scorecard_score": 55,
                "overdue_commitments": 2,
                "pending_approvals": 3,
                "unresolved_escalations": 1,
                "critical_dependencies": 2,
            },
            {
                "client_key": "C2",
                "scorecard_score": 90,
                "overdue_commitments": 0,
                "pending_approvals": 0,
                "unresolved_escalations": 0,
                "critical_dependencies": 0,
            },
        ],
    )

    assert result["account_count"] == 2
    assert result["red_account_count"] == 1
    assert result["accounts"][0]["client_key"] == "C1"
    assert result["decision_support_only"] is True
    assert result["automatic_account_action"] is False