from tests.conftest import unscoped_tables
from app.modules.accounting_journals.schema import GstFacts
from app.modules.accounting_journals.service import determine_gst
from app.modules.api_migration_gates.schema import CompletionGateRequest
from app.modules.approval_orchestration.schema import ParallelGroupCreate
from app.modules.cost_to_serve.schema import CostRateUpsert
from app.modules.month_end_close.schema import CloseCalendarUpsert
from app.modules.qa_review.schema import QaPolicyUpsert
from app.modules.recurring_obligations.schema import RecurringObligationRuleUpsert
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS
from app.modules.voice_offer_runtime.router import (
    _decode,
    _encode,
)
from app.modules.voice_offer_runtime.schema import VoiceOfferDecision


def test_gst_intra_state():
    result = determine_gst(
        GstFacts(
            seller_state_code="36",
            place_of_supply_state_code="36",
            rate_percent=18,
        )
    )

    assert result["supply_type"] == "intra_state"
    assert result["cgst_rate"] == 9
    assert result["sgst_rate"] == 9
    assert result["igst_rate"] == 0


def test_gst_inter_state():
    result = determine_gst(
        GstFacts(
            seller_state_code="36",
            place_of_supply_state_code="37",
            rate_percent=18,
        )
    )

    assert result["supply_type"] == "inter_state"
    assert result["igst_rate"] == 18


def test_parallel_approval_schema():
    value = ParallelGroupCreate(
        approval_request_id="507f1f77bcf86cd799439011",
        mode="quorum",
        quorum=2,
        roles=[
            "operations",
            "platform_admin",
        ],
    )

    assert value.quorum == 2


def test_close_calendar_schema():
    value = CloseCalendarUpsert(
        key="CLOSE",
        name="Close",
    )

    assert value.close_day_offset == 5


def test_cost_rate_schema():
    value = CostRateUpsert(
        key="VOICE",
        channel="voice",
        hourly_cost=100,
    )

    assert value.currency == "INR"


def test_qa_policy_schema():
    value = QaPolicyUpsert(
        key="QA"
    )

    assert value.minimum_score == 80


def test_voice_offer_schema():
    value = VoiceOfferDecision(
        decision="accept"
    )

    assert value.decision == "accept"


def test_completion_gate_schema():
    value = CompletionGateRequest(
        campaign_id="campaign",
        consumer_key="consumer",
    )

    assert value.consumer_key == "consumer"


def test_supervisor_token_roundtrip(monkeypatch):
    monkeypatch.setenv(
        "PRACSUPPORT_SUPERVISOR_WS_SECRET",
        "batch35-test-secret",
    )

    token = _encode(
        {
            "tenant_id":
                "tenant",
            "tenant_key":
                "PRACSUPPORT",
            "user_id":
                "user",
            "workspace_role":
                "operations",
            "scope":
                "voice.supervisor",
            "iat":
                9999999990,
            "exp":
                9999999999,
        }
    )

    claims = _decode(
        token
    )

    assert claims["scope"] == "voice.supervisor"
    assert claims["tenant_key"] == "PRACSUPPORT"


def test_recurring_obligation_schema():
    value = RecurringObligationRuleUpsert(
        key="MONTHLY",
        contract_id="507f1f77bcf86cd799439011",
        title="Monthly report",
        cadence="monthly",
        start_date="2026-08-20T00:00:00+00:00",
    )

    assert value.cadence == "monthly"


def test_batch35_collections_tenant_scoped():
    required = {
        "approval_delegations",
        "approval_substitutions",
        "approval_stage_groups",
        "approval_stage_votes",
        "approval_quorum_results",
        "recurring_obligation_rules",
        "recurring_obligation_instances",
        "obligation_completion_actions",
        "obligation_audit_exports",
        "gst_determination_profiles",
        "gst_determination_runs",
        "accounting_journals",
        "accounting_journal_lines",
        "gl_posting_batches",
        "gl_posting_events",
        "month_end_close_calendars",
        "month_end_close_periods",
        "month_end_close_tasks",
        "month_end_close_events",
        "cost_to_serve_rates",
        "cost_to_serve_events",
        "customer_cost_to_serve_snapshots",
        "voice_offer_events",
        "voice_offer_attempts",
        "voice_runtime_normalized_events",
        "voice_runtime_call_state",
        "voice_supervisor_events",
        "qa_review_policies",
        "qa_review_assignments",
        "qa_review_decisions",
        "qa_calibration_sessions",
        "qa_coaching_opportunities",
        "qa_ai_assist_runs",
        "api_waiver_decisions",
        "api_waiver_expiry_events",
        "api_migration_evidence",
        "api_compatibility_test_suites",
        "api_compatibility_test_runs",
        "api_migration_completion_gates",
        "api_migration_gate_results",
    }

    missing = unscoped_tables(required)

    assert not missing, missing