from types import SimpleNamespace

from app.marketing.conversion_feedback.models import (
    ConversionFeedbackAuditEvent,
    ConversionFeedbackConfig,
    ConversionFeedbackJob,
    ConversionReconciliationIssue,
    MarketingConversionEvent,
)
from app.marketing.conversion_feedback.service import (
    build_google_payload,
    lead_is_qualified,
    opportunity_is_won,
    opportunity_stage_name,
    sha256_text,
)


def test_conversion_feedback_tables():

    assert (
        MarketingConversionEvent.__tablename__
        == "marketing_conversion_events"
    )

    assert (
        ConversionFeedbackConfig.__tablename__
        == "conversion_feedback_configs"
    )

    assert (
        ConversionFeedbackJob.__tablename__
        == "conversion_feedback_jobs"
    )

    assert (
        ConversionReconciliationIssue.__tablename__
        == "conversion_reconciliation_issues"
    )

    assert (
        ConversionFeedbackAuditEvent.__tablename__
        == "conversion_feedback_audit_events"
    )


def test_lead_qualification_detection():

    lead = SimpleNamespace(
        qualification="sales-qualified",
        stage="qualified",
        status="new",
    )

    assert lead_is_qualified(
        lead
    )


def test_opportunity_won_and_stage():

    opportunity = SimpleNamespace(
        is_won=True,
        won_at=None,
        stage=SimpleNamespace(
            name="Won"
        ),
        status="won",
    )

    assert opportunity_is_won(
        opportunity
    )

    assert opportunity_stage_name(
        opportunity
    ) == "Won"


def test_hash_is_deterministic():

    assert sha256_text(
        "test@example.com"
    ) == sha256_text(
        "test@example.com"
    )

    assert len(
        sha256_text(
            "test@example.com"
        )
    ) == 64


def test_google_payload_uses_click_id():

    event = SimpleNamespace(
        occurred_at=__import__(
            "datetime"
        ).datetime(
            2026,
            8,
            24,
            tzinfo=__import__(
                "datetime"
            ).timezone.utc,
        ),
        value_amount=100,
        currency_code="INR",
        event_key="won-revenue:1",
    )

    identity = SimpleNamespace(
        external_campaign_id="123",
    )

    config = SimpleNamespace(
        conversion_action_ref="customers/1/conversionActions/2",
        validate_only=True,
    )

    identifiers = {
        "hashed_email": None,
        "hashed_mobile": None,
        "gclid": "test-gclid",
        "gbraid": None,
        "wbraid": None,
        "consent_ok": True,
    }

    payload = build_google_payload(
        event,
        identity,
        config,
        identifiers,
    )

    assert payload[
        "gclid"
    ] == "test-gclid"

    assert payload[
        "consent_ad_user_data"
    ] == "GRANTED"