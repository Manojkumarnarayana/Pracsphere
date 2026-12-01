from app.modules.programs.logic import evaluate as evaluate_programs
from app.modules.project_portfolios.logic import evaluate as evaluate_portfolios
from app.modules.strategic_initiatives.logic import evaluate as evaluate_initiatives
from app.modules.program_milestones.logic import evaluate as evaluate_milestones
from app.modules.cross_project_dependencies.logic import evaluate as evaluate_dependencies
from app.modules.portfolio_health.logic import evaluate as evaluate_health
from app.modules.portfolio_capacity.logic import evaluate as evaluate_capacity
from app.modules.portfolio_raid.logic import evaluate as evaluate_raid
from app.modules.program_client_commitments.logic import evaluate as evaluate_commitments
from app.modules.portfolio_priority_scoring.logic import evaluate as evaluate_priority
from app.modules.portfolio_delivery_heatmap.logic import evaluate as evaluate_heatmap
from app.modules.executive_pmo_dashboard.logic import evaluate as evaluate_dashboard


def test_batch67_programs_health_is_advisory():
    result = evaluate_programs(total_projects=10, active_projects=9, at_risk_projects=2, critical_projects=1, milestone_completion_percent=75, client_commitments_at_risk=1)
    assert 0 <= result["program_health_score"] <= 100
    assert result["classification"] in {"GREEN", "AMBER", "RED"}
    assert result["automatic_program_change"] is False


def test_batch67_portfolio_risk_never_reprioritizes_automatically():
    result = evaluate_portfolios(total_projects=20, strategic_alignment_percent=85, at_risk_projects=4, blocked_projects=1, capacity_pressure_percent=70, commercial_risk_projects=2)
    assert result["portfolio_risk_score"] > 0
    assert result["automatic_portfolio_reprioritization"] is False


def test_batch67_strategic_initiative_alignment():
    result = evaluate_initiatives(target_outcomes=10, achieved_outcomes=6, linked_projects=8, aligned_projects=7, at_risk_projects=2, overdue_outcomes=1)
    assert result["outcome_progress_percent"] == 60
    assert result["project_alignment_percent"] == 87.5
    assert result["automatic_strategy_change"] is False


def test_batch67_program_milestone_risk_preserves_dates():
    result = evaluate_milestones(milestone_count=12, completed_count=7, overdue_count=2, at_risk_count=2, critical_dependency_count=1, average_slippage_days=4)
    assert result["milestone_risk_score"] > 0
    assert result["automatic_milestone_date_change"] is False


def test_batch67_cross_project_dependencies_are_advisory():
    result = evaluate_dependencies(dependency_count=10, blocked_count=2, overdue_count=2, critical_count=1, average_age_days=20, affected_project_count=5)
    assert result["dependency_risk_score"] > 0
    assert result["automatic_dependency_resolution"] is False
    assert result["automatic_project_date_change"] is False


def test_batch67_portfolio_health_rag():
    result = evaluate_health(schedule_risk_score=30, quality_risk_score=20, raid_risk_score=40, capacity_risk_score=35, commercial_risk_score=25, client_risk_score=15)
    assert 0 <= result["portfolio_health_score"] <= 100
    assert result["rag"] in {"GREEN", "AMBER", "RED"}
    assert result["automatic_intervention"] is False


def test_batch67_portfolio_capacity_never_changes_staffing():
    result = evaluate_capacity(available_hours=1000, demand_hours=1200, allocated_hours=950, overallocated_resources=3, critical_skill_gaps=2, unfilled_staffing_requests=4)
    assert result["demand_gap_hours"] == 200
    assert result["capacity_pressure_score"] > 0
    assert result["automatic_staffing_change"] is False


def test_batch67_portfolio_raid_preserves_human_decisions():
    result = evaluate_raid(risk_count=15, critical_risks=2, issue_count=10, critical_issues=1, blocked_dependencies=3, invalidated_assumptions=1, pending_decisions=4)
    assert result["portfolio_raid_attention_score"] > 0
    assert result["automatic_risk_acceptance"] is False
    assert result["automatic_issue_closure"] is False


def test_batch67_client_commitments_are_human_governed():
    result = evaluate_commitments(commitment_count=10, fulfilled_count=6, due_soon_count=2, overdue_count=1, at_risk_count=2, escalated_count=1)
    assert result["commitment_fulfilment_percent"] == 60
    assert result["automatic_commitment_change"] is False
    assert result["automatic_client_communication"] is False


def test_batch67_priority_score_is_recommendation_only():
    result = evaluate_priority(strategic_fit_score=90, customer_impact_score=80, risk_reduction_score=70, regulatory_urgency_score=60, value_signal_score=85, effort_size_score=30)
    assert result["recommended_priority"] in {"P1", "P2", "P3", "P4"}
    assert result["automatic_priority_change"] is False
    assert result["human_approval_required"] is True


def test_batch67_heatmap_does_not_take_project_action():
    result = evaluate_heatmap(project_count=20, green_projects=10, amber_projects=6, red_projects=3, unknown_projects=1, critical_dependency_projects=4)
    assert result["green_percent"] == 50
    assert result["red_percent"] == 15
    assert result["automatic_project_action"] is False


def test_batch67_executive_pmo_dashboard_is_advisory():
    result = evaluate_dashboard(at_risk_programs=2, at_risk_portfolios=1, slipping_milestones=4, critical_dependencies=3, capacity_pressure_score=65, client_escalations=2, quality_risk_score=30, commercial_risk_score=25)
    assert 0 <= result["executive_pmo_health_score"] <= 100
    assert result["classification"] in {"HEALTHY", "WATCH", "AT_RISK", "CRITICAL"}
    assert result["automatic_intervention"] is False
    assert result["advisory_only"] is True
