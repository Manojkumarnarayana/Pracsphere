from tests.conftest import unscoped_tables
import os

from app.modules.contract_pricing.schema import CommercialQuoteCreate
from app.modules.customer_health.schema import HealthPolicyUpsert
from app.modules.recording_media.service import _range_from_header
from app.modules.realtime_voice.service import mint_token, verify_token
from app.modules.sdk_governance.service import compare_schemas
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS


def test_realtime_voice_token_roundtrip(monkeypatch):
    monkeypatch.setenv(
        "PRACSUPPORT_REALTIME_VOICE_SECRET",
        "batch30-test-secret",
    )

    token = mint_token(
        {
            "sid":
                "session-1",
            "tenant_id":
                "tenant-1",
            "tenant_key":
                "PRACSUPPORT",
            "user_id":
                "user-1",
            "role":
                "agent",
            "exp":
                4102444800,
        }
    )

    claims = verify_token(
        token
    )

    assert claims[
        "sid"
    ] == "session-1"


def test_recording_range():
    assert _range_from_header(
        None,
        1000,
    ) == (
        0,
        999,
    )

    assert _range_from_header(
        "bytes=100-199",
        1000,
    ) == (
        100,
        199,
    )


def test_sdk_breaking_change_detection():
    baseline = {
        "operations": {
            "GET /api/v1/public-api/v1/items": {
                "parameters": [],
                "request_body_required":
                    False,
            }
        }
    }

    current = {
        "operations": {}
    }

    result = compare_schemas(
        baseline,
        current,
        {
            "fail_on_removed_operation":
                True,
            "fail_on_new_required_parameter":
                True,
            "fail_on_required_request_body":
                True,
        },
    )

    assert result[
        "recommended_bump"
    ] == "major"

    assert len(
        result[
            "breaking_changes"
        ]
    ) == 1


def test_health_policy_schema():
    value = HealthPolicyUpsert(
        key="DEFAULT"
    )

    assert value.healthy_threshold == 75


def test_commercial_quote_schema():
    value = CommercialQuoteCreate(
        customer_organization_id="customer-1",
        catalog_key="STANDARD-INR",
        lines=[
            {
                "sku":
                    "SUPPORT-ANNUAL",
                "quantity":
                    1,
            }
        ],
    )

    assert value.validity_days == 30


def test_batch30_collections_tenant_scoped():
    required = {
        "realtime_voice_sessions",
        "realtime_voice_events",
        "realtime_voice_tokens",
        "pbx_desired_states",
        "pbx_rendered_configs",
        "pbx_apply_jobs",
        "pbx_apply_audit",
        "recording_access_audit",
        "speaker_diarization_jobs",
        "speaker_diarization_results",
        "streaming_transcript_events",
        "streaming_coaching_events",
        "customer_health_policies",
        "customer_health_scores",
        "customer_health_history",
        "revenue_metric_snapshots",
        "revenue_pipeline_items",
        "renewal_playbook_definitions",
        "renewal_playbook_runs",
        "renewal_playbook_actions",
        "pricing_catalogs",
        "pricing_catalog_items",
        "pricing_rules",
        "commercial_quotes",
        "commercial_quote_lines",
        "commercial_quote_approvals",
        "api_schema_snapshots",
        "sdk_compatibility_policies",
        "sdk_compatibility_reports",
    }

    missing = unscoped_tables(required)

    assert not missing, missing