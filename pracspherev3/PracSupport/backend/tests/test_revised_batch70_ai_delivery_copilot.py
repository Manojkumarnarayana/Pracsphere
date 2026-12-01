from app.modules.project_health_summaries.logic import evaluate as evaluate_health
from app.modules.delay_risk_prediction.logic import evaluate as evaluate_delay
from app.modules.milestone_risk_prediction.logic import evaluate as evaluate_milestone
from app.modules.blocker_summarization.logic import evaluate as evaluate_blockers
from app.modules.raid_recommendations.logic import evaluate as evaluate_raid
from app.modules.meeting_action_extraction.logic import evaluate as evaluate_meeting
from app.modules.status_report_generation.logic import evaluate as evaluate_status
from app.modules.client_update_drafting.logic import evaluate as evaluate_client
from app.modules.delivery_plan_recommendations.logic import evaluate as evaluate_plan
from app.modules.resource_risk_recommendations.logic import evaluate as evaluate_resource
from app.modules.scope_change_impact_explanation.logic import evaluate as evaluate_scope
from app.modules.executive_project_summaries.logic import evaluate as evaluate_executive
from app.modules.evidence_backed_ai_explanations.logic import evaluate as evaluate_evidence
from app.modules.ai_action_approval_controls.logic import evaluate as evaluate_approvals


def test_batch70_project_health_is_advisory():
    result = evaluate_health(schedule_variance_percent=20, open_critical_risks=2, overdue_milestones=1, quality_risk_score=30, commercial_risk_score=20, resource_pressure_score=40)
    assert 0 <= result["project_health_risk_score"] <= 100
    assert result["automatic_status_change"] is False
    assert result["human_review_required"] is True


def test_batch70_delay_prediction_never_rebaselines():
    result = evaluate_delay(overdue_tasks=8, blocked_dependencies=2, schedule_variance_percent=25, milestone_slippage_days=5, unresolved_critical_issues=1, recent_scope_changes=2)
    assert result["delay_risk_score"] > 0
    assert result["automatic_schedule_change"] is False
    assert result["automatic_rebaseline"] is False


def test_batch70_milestone_prediction_never_accepts():
    result = evaluate_milestone(completion_percent=65, overdue_days=3, open_blockers=2, incomplete_dependencies=2, acceptance_readiness_percent=50, resource_pressure_score=40)
    assert result["milestone_risk_score"] > 0
    assert result["automatic_milestone_date_change"] is False
    assert result["automatic_acceptance"] is False


def test_batch70_blocker_summary_never_resolves():
    result = evaluate_blockers(blockers_total=6, critical_blockers=2, overdue_blockers=2, external_blockers=1, unresolved_days_max=8, evidence_items=6)
    assert result["blocker_severity_score"] > 0
    assert result["automatic_blocker_resolution"] is False
    assert result["summary_requires_source_links"] is True


def test_batch70_raid_recommendations_never_close_or_accept():
    result = evaluate_raid(risks_open=5, assumptions_open=3, issues_open=4, dependencies_open=6, critical_items=2, overdue_actions=3)
    assert result["raid_pressure_score"] > 0
    assert result["automatic_risk_acceptance"] is False
    assert result["automatic_issue_closure"] is False


def test_batch70_meeting_extraction_requires_confirmation():
    result = evaluate_meeting(transcript_segments=20, extracted_actions=5, missing_owners=1, missing_due_dates=1, evidence_spans=5, extraction_confidence=90)
    assert result["action_quality_score"] > 0
    assert result["automatic_task_creation"] is False
    assert result["automatic_assignment"] is False
    assert result["human_confirmation_required"] is True


def test_batch70_status_report_is_draft_only():
    result = evaluate_status(milestones_total=10, milestones_on_track=7, risks_open=4, issues_open=3, dependencies_blocked=1, evidence_items=8)
    assert result["report_readiness_score"] >= 0
    assert result["generated_report_is_draft"] is True
    assert result["automatic_publication"] is False


def test_batch70_client_update_never_sends():
    result = evaluate_client(client_commitments=8, client_actions_pending=2, critical_risks=1, overdue_items=2, accepted_deliverables=4, evidence_items=7)
    assert result["client_update_sensitivity_score"] > 0
    assert result["draft_only"] is True
    assert result["automatic_client_send"] is False


def test_batch70_plan_recommendations_never_change_plan():
    result = evaluate_plan(plan_items=20, slipping_items=4, dependency_conflicts=2, capacity_gaps=1, scope_changes=2, critical_path_risks=1)
    assert result["plan_intervention_score"] > 0
    assert result["automatic_plan_change"] is False
    assert result["automatic_delivery_date_change"] is False


def test_batch70_resource_recommendations_never_staff():
    result = evaluate_resource(demand_hours=1000, capacity_hours=800, overallocated_people=2, skill_gaps=2, critical_roles_unfilled=1, utilization_percent=110)
    assert result["resource_risk_score"] > 0
    assert result["automatic_staffing"] is False
    assert result["automatic_reallocation"] is False


def test_batch70_scope_explanation_never_approves_scope():
    result = evaluate_scope(requirements_impacted=5, deliverables_impacted=3, milestones_impacted=2, effort_delta_percent=15, risk_delta_score=35, commercial_signal_count=2)
    assert result["scope_change_impact_score"] > 0
    assert result["automatic_scope_approval"] is False
    assert result["automatic_baseline_change"] is False
    assert result["accounting_logic_used"] is False


def test_batch70_executive_summary_is_advisory():
    result = evaluate_executive(projects_total=10, red_projects=2, amber_projects=3, slipping_milestones=4, client_escalations=1, critical_dependencies=2)
    assert result["executive_attention_score"] > 0
    assert result["summary_is_advisory"] is True
    assert result["automatic_project_status_change"] is False


def test_batch70_evidence_explanations_flag_unsupported_claims():
    result = evaluate_evidence(claims_total=10, claims_with_evidence=8, unsupported_claims=2, evidence_sources=5, stale_evidence_items=1, confidence_score=85)
    assert 0 <= result["explanation_trust_score"] <= 100
    assert result["source_citations_required"] is True
    assert result["unsupported_claims_must_be_flagged"] is True


def test_batch70_ai_action_controls_require_human_approval():
    result = evaluate_approvals(proposed_actions=8, approval_required_actions=8, approved_actions=3, rejected_actions=2, expired_actions=1, policy_violations=1)
    assert result["human_approval_required"] is True
    assert result["automatic_governed_action_execution"] is False
    assert result["approval_bypass_allowed"] is False
    assert result["audit_event_required"] is True