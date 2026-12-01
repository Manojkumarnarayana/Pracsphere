from app.marketing.automation.models import (
    AudienceSegment,
    AudienceSegmentMembership,
    AutomationTrigger,
    CampaignAudienceLink,
    MarketingActionQueue,
    MarketingAutomationAuditEvent,
    MarketingFrequencyCap,
    MarketingJourney,
    MarketingJourneyStep,
    MarketingSuppressionEntry,
)
from app.marketing.automation.service import (
    compare,
    normalize_channel,
    normalize_suppression_value,
    slugify,
)


def test_automation_tables():

    assert (
        AudienceSegment.__tablename__
        == "audience_segments"
    )

    assert (
        AudienceSegmentMembership.__tablename__
        == "audience_segment_memberships"
    )

    assert (
        CampaignAudienceLink.__tablename__
        == "campaign_audience_links"
    )

    assert (
        MarketingSuppressionEntry.__tablename__
        == "marketing_suppression_entries"
    )

    assert (
        AutomationTrigger.__tablename__
        == "automation_triggers"
    )

    assert (
        MarketingJourney.__tablename__
        == "marketing_journeys"
    )

    assert (
        MarketingJourneyStep.__tablename__
        == "marketing_journey_steps"
    )

    assert (
        MarketingFrequencyCap.__tablename__
        == "marketing_frequency_caps"
    )

    assert (
        MarketingActionQueue.__tablename__
        == "marketing_action_queue"
    )

    assert (
        MarketingAutomationAuditEvent.__tablename__
        == "marketing_automation_audit_events"
    )


def test_channel_normalization():

    assert normalize_channel(
        "WA"
    ) == "whatsapp"

    assert normalize_channel(
        "google"
    ) == "google-ads"


def test_suppression_normalization():

    value_type, value = normalize_suppression_value(
        "email",
        " Test@Example.COM ",
    )

    assert value_type == "email"

    assert value == "test@example.com"


def test_rule_comparison():

    assert compare(
        "Qualified",
        "eq",
        "qualified",
    )

    assert compare(
        50,
        "gte",
        40,
    )

    assert compare(
        "Startup Compliance",
        "contains",
        "compliance",
    )


def test_slugify():

    assert slugify(
        "High Intent Leads"
    ) == "high-intent-leads"