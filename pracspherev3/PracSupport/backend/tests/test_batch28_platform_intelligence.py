from tests.conftest import unscoped_tables
from app.modules.agent_assist.schema import AssistRequest
from app.modules.agent_assist.service import classify_text
from app.modules.content_security.schema import DlpPolicyUpsert
from app.modules.customer_journey.schema import FunnelUpsert
from app.modules.quality_management.schema import ScorecardUpsert
from app.modules.sdk_generation.schema import SdkGenerateRequest
from app.modules.tenancy.scope import TENANT_SCOPED_COLLECTIONS
from app.modules.voice_platform.schema import SipTrunkUpsert
from app.modules.workforce_management.schema import ForecastRequest


def test_agent_assist_classification():
    result = classify_text(
        "Production is down and this is urgent"
    )

    assert result[
        "intent"
    ] == "incident_support"

    assert result[
        "priority_hint"
    ] in {
        "P1",
        "P2",
    }


def test_assist_schema():
    value = AssistRequest(
        conversation_id="abc"
    )

    assert value.purpose == "full"


def test_voice_schema():
    value = SipTrunkUpsert(
        key="DEFAULT",
        host="sip.local",
    )

    assert value.port == 5060
    assert value.transport == "tls"


def test_wfm_schema():
    value = ForecastRequest(
        queue_key="service-desk"
    )

    assert value.horizon_days == 7


def test_qa_schema():
    value = ScorecardUpsert(
        key="QA",
        name="QA",
    )

    assert value.passing_score == 80


def test_dlp_schema():
    value = DlpPolicyUpsert(
        key="DLP",
        name="DLP",
    )

    assert value.mode == "detect"


def test_journey_schema():
    value = FunnelUpsert(
        key="FUNNEL",
        name="Funnel",
        steps=[
            "a",
            "b",
        ],
    )

    assert len(
        value.steps
    ) == 2


def test_sdk_schema():
    value = SdkGenerateRequest(
        language="typescript"
    )

    assert value.api_version == "v1"


def test_batch28_collections_tenant_scoped():
    required = {
        "agent_assist_requests",
        "agent_assist_results",
        "agent_assist_feedback",
        "conversation_classifications",
        "voice_sip_trunks",
        "voice_queues",
        "voice_ivr_flows",
        "voice_call_sessions",
        "voice_call_events",
        "voice_agent_devices",
        "wfm_shift_templates",
        "wfm_shifts",
        "wfm_forecasts",
        "wfm_staffing_requirements",
        "wfm_adherence_snapshots",
        "qa_scorecards",
        "qa_reviews",
        "qa_review_answers",
        "qa_calibration_sessions",
        "content_security_policies",
        "dlp_findings",
        "malware_scan_jobs",
        "malware_scan_results",
        "journey_events",
        "journey_sessions",
        "journey_funnels",
        "journey_snapshots",
        "sdk_generation_jobs",
        "sdk_artifacts",
    }

    missing = unscoped_tables(required)

    assert not missing, missing