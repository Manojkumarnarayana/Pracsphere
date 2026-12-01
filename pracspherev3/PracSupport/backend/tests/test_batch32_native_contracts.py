from tests.conftest import unscoped_tables
from app.modules.api_consumer_impact.schema import ImpactAnalysisRequest
from app.modules.auto_audio_redaction.service import detect_sensitive
from app.modules.contract_lifecycle.schema import (
    ClauseUpsert,
    ContractAmendmentCreate,
)
from app.modules.native_voice_adapters.schema import NativeAdapterConfigUpsert
from app.modules.retention_analytics.schema import RetentionSnapshotRequest
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS
from app.modules.turn_provisioning.service import _render_config
from app.modules.usage_billing.schema import UsageBillingPolicyUpsert


def test_turn_config_render():
    text = _render_config(
        {
            "realm":
                "turn.example.test",
            "listening_port":
                3478,
            "tls_listening_port":
                5349,
            "relay_min_port":
                49160,
            "relay_max_port":
                49200,
        },
        "secret-value",
    )

    assert "use-auth-secret" in text
    assert "static-auth-secret=secret-value" in text
    assert "realm=turn.example.test" in text


def test_native_livekit_schema():
    value = NativeAdapterConfigUpsert(
        key="LIVEKIT",
        adapter_type="livekit_sip",
        base_url="http://127.0.0.1:7880",
    )

    assert value.priority == 100


def test_sensitive_detection():
    text = (
        "Email user@example.com and PAN ABCDE1234F "
        "with possible Aadhaar 1234 5678 9012."
    )

    findings = detect_sensitive(
        text,
        [
            "email",
            "pan_india",
            "aadhaar_candidate",
        ],
    )

    detectors = {
        item[
            "detector"
        ]
        for item in findings
    }

    assert "email" in detectors
    assert "pan_india" in detectors
    assert "aadhaar_candidate" in detectors


def test_usage_billing_schema():
    value = UsageBillingPolicyUpsert(
        key="API",
        metric_key="API_REQUEST",
        unit_price=0.01,
    )

    assert value.currency == "INR"


def test_retention_schema():
    value = RetentionSnapshotRequest()

    assert value.cohort_months == 12


def test_contract_lifecycle_schemas():
    clause = ClauseUpsert(
        key="TERM",
        title="Term",
        body="Example",
    )

    amendment = ContractAmendmentCreate(
        contract_id="507f1f77bcf86cd799439011",
        amendment_type="scope_change",
        effective_date="2026-08-20T00:00:00+00:00",
        summary="Example",
    )

    assert clause.category == "general"
    assert amendment.approval_required is True


def test_api_impact_schema():
    value = ImpactAnalysisRequest(
        method="GET",
        path="/api/v1/public-api/v1/incidents",
    )

    assert value.lookback_days == 90


def test_batch32_collections_tenant_scoped():
    required = {
        "turn_server_profiles",
        "turn_secret_versions",
        "turn_rotation_runs",
        "native_voice_adapter_configs",
        "native_voice_calls",
        "native_voice_adapter_events",
        "audio_stream_sessions",
        "audio_stream_chunks",
        "audio_stream_transcripts",
        "automatic_redaction_policies",
        "automatic_redaction_runs",
        "success_playbook_definitions",
        "success_playbook_runs",
        "success_playbook_tasks",
        "renewal_interventions",
        "usage_billing_policies",
        "usage_billing_runs",
        "usage_invoice_consumptions",
        "billing_invoice_lines",
        "revenue_cohort_snapshots",
        "revenue_retention_snapshots",
        "contract_amendments",
        "cpq_ramp_schedules",
        "cpq_coterm_quotes",
        "contract_documents",
        "contract_clauses",
        "contract_clause_versions",
        "contract_document_links",
        "generated_commercial_documents",
        "api_consumers",
        "api_consumer_operations",
        "api_sunset_impact_reports",
    }

    missing = unscoped_tables(required)

    assert not missing, missing