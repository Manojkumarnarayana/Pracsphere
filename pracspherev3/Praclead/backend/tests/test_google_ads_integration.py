from decimal import Decimal
from types import SimpleNamespace

from app.integrations.google_ads.models import (
    GoogleAdsAdGroup,
    GoogleAdsCampaign,
    GoogleAdsClickAttribution,
    GoogleAdsConnection,
    GoogleAdsConversionUpload,
    GoogleAdsDailyMetric,
    GoogleAdsKeyword,
    GoogleAdsSyncAuditEvent,
)
from app.integrations.google_ads.service import (
    conversion_payload,
    normalize_api_version,
    normalize_customer_id,
)


def test_google_ads_tables():

    assert (
        GoogleAdsConnection.__tablename__
        == "google_ads_connections"
    )

    assert (
        GoogleAdsCampaign.__tablename__
        == "google_ads_campaigns"
    )

    assert (
        GoogleAdsAdGroup.__tablename__
        == "google_ads_ad_groups"
    )

    assert (
        GoogleAdsKeyword.__tablename__
        == "google_ads_keywords"
    )

    assert (
        GoogleAdsDailyMetric.__tablename__
        == "google_ads_daily_metrics"
    )

    assert (
        GoogleAdsClickAttribution.__tablename__
        == "google_ads_click_attributions"
    )

    assert (
        GoogleAdsConversionUpload.__tablename__
        == "google_ads_conversion_uploads"
    )

    assert (
        GoogleAdsSyncAuditEvent.__tablename__
        == "google_ads_sync_audit_events"
    )


def test_customer_id_normalization():

    assert (
        normalize_customer_id(
            "123-456-7890"
        )
        == "1234567890"
    )


def test_api_version_normalization():

    assert (
        normalize_api_version(
            "25"
        )
        == "v25"
    )

    assert (
        normalize_api_version(
            "v25"
        )
        == "v25"
    )


def test_conversion_payload_uses_click_id():

    item = SimpleNamespace(
        conversion_action=(
            "customers/123/conversionActions/456"
        ),
        conversion_date_time=(
            "2026-08-24 12:00:00+05:30"
        ),
        conversion_value=(
            Decimal(
                "1500.00"
            )
        ),
        currency_code="INR",
        order_id="ORDER-1",
        gclid="gclid-value",
        gbraid=None,
        wbraid=None,
        consent_ad_user_data="GRANTED",
        validate_only=True,
    )

    payload = conversion_payload(
        item
    )

    assert payload[
        "partialFailure"
    ] is True

    assert payload[
        "validateOnly"
    ] is True

    assert payload[
        "conversions"
    ][
        0
    ][
        "gclid"
    ] == "gclid-value"