from __future__ import annotations

from app.modules.canary_cohorts.logic import eligible_for_cohort
from app.modules.customer_outcome_scoring.logic import score_outcome
from app.modules.knowledge_freshness.logic import freshness_state
from app.modules.otlp_dependency_correlation.logic import correlate_dependencies
from app.modules.provider_resilience.logic import recommend_region
from app.modules.routing_experiments.logic import assign_variant, evaluate_experiment
from app.modules.rule_chain_promotion.logic import promotion_gate, version_hash
from app.modules.service_ops_timeline.logic import replay_plan
from app.modules.skill_demand_forecasting.logic import forecast_skill_demand
from app.modules.workforce_intraday.logic import adherence_state, coverage_forecast


def test_batch46_workforce_controls():
    adherence = adherence_state(
        scheduled_minutes=480,
        available_minutes=450,
        handled_minutes=360,
    )

    assert adherence["state"] == "ON_TRACK"

    coverage = coverage_forecast(
        required_agents=10,
        scheduled_agents=10,
        acknowledged_agents=8,
        unavailable_agents=1,
    )

    assert coverage["coverage_gap"] == 3
    assert coverage["automatic_reassignment"] is False


def test_batch46_skill_forecast():
    result = forecast_skill_demand(
        [
            10,
            11,
            12,
            13,
            14,
            15,
            16,
        ]
    )

    assert result["forecast"] > 0
    assert result["trend"] == "UP"


def test_batch46_routing_experiment_is_governed():
    assignment = assign_variant(
        subject_key="CASE-1",
        experiment_key="EXP-1",
        control_percent=50,
    )

    assert assignment["variant"] in {
        "CONTROL",
        "TREATMENT",
    }

    assert assignment["automatic_policy_promotion"] is False

    evaluation = evaluate_experiment(
        control_metric=100,
        treatment_metric=90,
        lower_is_better=True,
    )

    assert evaluation["treatment_better"] is True
    assert evaluation["automatic_promotion"] is False


def test_batch46_provider_failover_is_recommendation_only():
    result = recommend_region(
        [
            {
                "region_key": "apac",
                "state": "OPEN",
                "availability_percent": 90,
            },
            {
                "region_key": "emea",
                "state": "HEALTHY",
                "availability_percent": 99.9,
                "error_rate_percent": 0.1,
                "latency_ms": 80,
            },
        ]
    )

    assert result["recommended_region"] == "emea"
    assert result["automatic_failover_executed"] is False


def test_batch46_outcome_score_explainable():
    result = score_outcome(
        {
            "objective_progress": 80,
            "milestone_health": 80,
            "adoption": 70,
            "support_health": 90,
        }
    )

    assert result["outcome_score"] > 0
    assert "explainability" in result


def test_batch46_canary_cohort_keeps_batch45_gate():
    result = eligible_for_cohort(
        subject_key="CUSTOMER-1",
        rollout_key="ROLLOUT-1",
        rollout_percent=100,
    )

    assert result["eligible"] is True
    assert result["automatic_stage_progression"] is False
    assert result["existing_batch45_approval_gate_required"] is True


def test_batch46_knowledge_never_auto_unpublishes():
    from datetime import datetime, timedelta, timezone

    result = freshness_state(
        last_reviewed_at=datetime.now(timezone.utc) - timedelta(days=200),
        review_interval_days=180,
    )

    assert result["state"] == "EXPIRED"
    assert result["automatic_unpublish"] is False


def test_batch46_dependency_correlation_no_auto_root_cause():
    result = correlate_dependencies(
        [
            {
                "service_key": "api",
                "anomaly": True,
                "dependencies": ["db"],
            },
            {
                "service_key": "db",
                "anomaly": True,
                "dependencies": [],
            },
        ]
    )

    assert len(result["correlated_edges"]) == 1
    assert result["automatic_root_cause_assignment"] is False


def test_batch46_rule_promotion_is_manual():
    assert len(version_hash({"rule": "x"})) == 64

    result = promotion_gate(
        regression_passed=True,
        dry_run_passed=True,
        approval_state="approved",
    )

    assert result["eligible"] is True
    assert result["automatic_promotion"] is False


def test_batch46_replay_is_simulation_only():
    result = replay_plan(
        [
            {
                "created_at": "2026-08-20T10:00:00Z",
                "event_type": "incident.opened",
                "summary": "Test",
            }
        ]
    )

    assert result["simulation_only"] is True
    assert result["downstream_actions_executed"] is False
    assert result["replay_mutates_production"] is False