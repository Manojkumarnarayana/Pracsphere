from app.modules.all_project_live_health.logic import evaluate as evaluate_live_health
from app.modules.rag_projects.logic import evaluate as evaluate_rag
from app.modules.slipping_milestones.logic import evaluate as evaluate_slipping
from app.modules.at_risk_deliverables.logic import evaluate as evaluate_deliverables
from app.modules.critical_dependencies.logic import evaluate as evaluate_dependencies
from app.modules.resource_pressure.logic import evaluate as evaluate_resources
from app.modules.command_center_client_escalations.logic import evaluate as evaluate_escalations
from app.modules.scope_risk.logic import evaluate as evaluate_scope
from app.modules.quality_risk.logic import evaluate as evaluate_quality
from app.modules.commercial_risk_signals.logic import evaluate as evaluate_commercial
from app.modules.recommended_interventions.logic import evaluate as evaluate_interventions
from app.modules.executive_delivery_digest.logic import evaluate as evaluate_digest
from app.modules.delivery_war_room.logic import evaluate as evaluate_war_room
from app.modules.portfolio_command_center.logic import evaluate as evaluate_portfolio


def test_batch71_live_health_is_observational():
    result = evaluate_live_health(projects_total=20, healthy_projects=10, watch_projects=4, at_risk_projects=4, critical_projects=2, stale_projects=2, data_freshness_percent=90)
    assert 0 <= result["portfolio_health_score"] <= 100
    assert result["read_only_observation"] is True
    assert result["automatic_project_status_change"] is False


def test_batch71_rag_projects_never_auto_override():
    result = evaluate_rag(schedule_risk_score=70, scope_risk_score=50, quality_risk_score=40, resource_risk_score=30, commercial_risk_score=20, critical_dependencies=2)
    assert result["rag_status"] in {"GREEN", "AMBER", "RED"}
    assert result["status_is_advisory"] is True
    assert result["automatic_rag_override"] is False


def test_batch71_slipping_milestones_never_rebaseline():
    result = evaluate_slipping(milestones_total=10, overdue_milestones=3, average_slippage_days=5, max_slippage_days=12, blocked_milestones=2, critical_path_milestones=1)
    assert result["milestone_slippage_pressure_score"] > 0
    assert result["automatic_milestone_date_change"] is False
    assert result["automatic_rebaseline"] is False


def test_batch71_at_risk_deliverables_never_accept_or_reject():
    result = evaluate_deliverables(deliverables_total=10, overdue_deliverables=2, failed_reviews=1, open_critical_defects=1, blocked_dependencies=2, acceptance_readiness_percent=60)
    assert result["deliverable_risk_score"] > 0
    assert result["automatic_acceptance"] is False
    assert result["automatic_rejection"] is False


def test_batch71_dependencies_never_auto_resolve():
    result = evaluate_dependencies(open_dependencies=8, critical_dependencies=2, blocked_dependencies=2, overdue_dependencies=2, cross_project_dependencies=3, max_age_days=20)
    assert result["dependency_pressure_score"] > 0
    assert result["automatic_dependency_resolution"] is False
    assert result["automatic_dependency_satisfaction"] is False


def test_batch71_resource_pressure_never_staffs():
    result = evaluate_resources(demand_hours=1200, capacity_hours=900, overallocated_people=3, critical_skill_gaps=2, utilization_percent=115, unfilled_critical_roles=1)
    assert result["resource_pressure_score"] > 0
    assert result["automatic_staffing"] is False
    assert result["automatic_reallocation"] is False


def test_batch71_client_escalations_remain_human_governed():
    result = evaluate_escalations(open_escalations=4, critical_escalations=1, overdue_escalations=2, max_age_days=12, missed_commitments=1, pending_client_actions=2)
    assert result["client_escalation_pressure_score"] > 0
    assert result["automatic_client_contact"] is False
    assert result["automatic_escalation_closure"] is False


def test_batch71_scope_risk_never_changes_scope():
    result = evaluate_scope(unapproved_requirements=3, open_change_requests=2, scope_creep_items=2, baseline_deltas=1, impacted_deliverables=4, impact_score=55)
    assert result["scope_risk_score"] > 0
    assert result["scope_creep_advisory_only"] is True
    assert result["automatic_scope_change"] is False
    assert result["automatic_baseline_change"] is False


def test_batch71_quality_risk_never_accepts_or_closes():
    result = evaluate_quality(open_critical_defects=2, failed_qa_checkpoints=1, failed_uat_items=1, rework_items=3, quality_exceptions=1, first_pass_acceptance_percent=70)
    assert result["quality_risk_score"] > 0
    assert result["automatic_defect_closure"] is False
    assert result["automatic_uat_acceptance"] is False
    assert result["automatic_quality_exception_approval"] is False


def test_batch71_commercial_signals_keep_pracsync_boundary():
    result = evaluate_commercial(billing_milestones_at_risk=2, overdue_invoice_signals=1, revenue_at_risk_percent=30, margin_risk_score=45, budget_consumption_percent=110, profitability_risk_score=40)
    assert result["commercial_risk_score"] > 0
    assert result["accounting_source_of_truth"] == "PracSync"
    assert result["accounting_logic_used"] is False
    assert result["automatic_invoice_posting"] is False


def test_batch71_interventions_are_recommendations_only():
    result = evaluate_interventions(red_projects=2, critical_dependencies=3, resource_hotspots=2, client_escalations=1, scope_risks=2, quality_risks=1)
    assert result["intervention_priority_score"] > 0
    assert result["recommendations_are_advisory"] is True
    assert result["automatic_intervention_execution"] is False
    assert result["human_approval_required"] is True


def test_batch71_executive_digest_never_changes_status():
    result = evaluate_digest(projects_total=15, red_projects=3, amber_projects=4, slipping_milestones=5, critical_dependencies=2, client_escalations=2)
    assert result["executive_attention_score"] > 0
    assert result["digest_is_advisory"] is True
    assert result["automatic_project_status_change"] is False
    assert result["automatic_publication"] is False


def test_batch71_war_room_requires_human_activation():
    result = evaluate_war_room(critical_projects=2, blocked_milestones=3, critical_dependencies=3, unresolved_escalations=2, overdue_actions=4, pending_decisions=2)
    assert result["war_room_pressure_score"] > 0
    assert result["automatic_war_room_activation"] is False
    assert result["automatic_escalation"] is False
    assert result["human_activation_required"] is True


def test_batch71_portfolio_command_center_is_read_only():
    result = evaluate_portfolio(portfolios_total=4, red_portfolios=1, red_projects=3, capacity_pressure_score=60, scope_risk_score=50, quality_risk_score=40, commercial_risk_score=30)
    assert result["portfolio_command_attention_score"] > 0
    assert result["command_center_is_read_only"] is True
    assert result["automatic_portfolio_reprioritization"] is False
    assert result["automatic_membership_change"] is False