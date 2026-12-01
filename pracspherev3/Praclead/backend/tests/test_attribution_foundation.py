from app.marketing.attribution.models import (
    LeadAttribution,
    LeadAttributionTouch,
)
from app.marketing.attribution.service import (
    percentage,
)


def test_attribution_tables():
    assert (
        LeadAttribution.__tablename__
        == "lead_attributions"
    )

    assert (
        LeadAttributionTouch.__tablename__
        == "lead_attribution_touches"
    )


def test_attribution_columns():
    columns = {
        column.name
        for column
        in LeadAttribution
        .__table__
        .columns
    }

    expected = {
        "lead_id",
        "original_source_id",
        "original_channel",
        "first_source_id",
        "first_channel",
        "first_utm_source",
        "first_utm_medium",
        "first_utm_campaign",
        "first_touch_at",
        "last_source_id",
        "last_channel",
        "last_utm_source",
        "last_utm_medium",
        "last_utm_campaign",
        "last_touch_at",
    }

    assert expected.issubset(
        columns
    )


def test_attribution_touch_columns():
    columns = {
        column.name
        for column
        in LeadAttributionTouch
        .__table__
        .columns
    }

    expected = {
        "lead_id",
        "source_id",
        "mapping_id",
        "captured_by_id",
        "touch_type",
        "channel",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "landing_page",
        "referrer",
        "occurred_at",
    }

    assert expected.issubset(
        columns
    )


def test_attribution_percentage():
    assert (
        percentage(
            2,
            4,
        )
        == 50.0
    )

    assert (
        percentage(
            1,
            0,
        )
        == 0.0
    )