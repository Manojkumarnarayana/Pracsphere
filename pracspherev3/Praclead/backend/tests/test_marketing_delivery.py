from app.marketing.delivery.models import (
    DeliveryAttempt,
    DeliveryAuditEvent,
    DeliveryProviderAccount,
    DeliveryQueueClaim,
    DeliveryTemplate,
    DeliveryUnsubscribe,
    DeliveryWebhookEvent,
)
from app.marketing.delivery.service import (
    normalize_delivery_channel,
    normalize_success_statuses,
    render_value,
)


def test_delivery_tables():

    assert (
        DeliveryProviderAccount.__tablename__
        == "delivery_provider_accounts"
    )

    assert (
        DeliveryTemplate.__tablename__
        == "delivery_templates"
    )

    assert (
        DeliveryQueueClaim.__tablename__
        == "delivery_queue_claims"
    )

    assert (
        DeliveryAttempt.__tablename__
        == "delivery_attempts"
    )

    assert (
        DeliveryWebhookEvent.__tablename__
        == "delivery_webhook_events"
    )

    assert (
        DeliveryUnsubscribe.__tablename__
        == "delivery_unsubscribes"
    )

    assert (
        DeliveryAuditEvent.__tablename__
        == "delivery_audit_events"
    )


def test_channel_normalization():

    assert normalize_delivery_channel(
        "mail"
    ) == "email"

    assert normalize_delivery_channel(
        "text"
    ) == "sms"

    assert normalize_delivery_channel(
        "wa"
    ) == "whatsapp"


def test_success_statuses():

    assert normalize_success_statuses(
        "[200,202]"
    ) == {
        200,
        202,
    }


def test_request_template_render():

    value = render_value(
        {
            "to": "{{to}}",
            "payload": "{{payload}}",
        },
        {
            "to": "test@example.com",
            "payload": {
                "body": "Hello",
            },
            "sender": None,
            "channel": "email",
            "action_type": "send-message",
            "lead_id": "1",
        },
    )

    assert value[
        "to"
    ] == "test@example.com"

    assert value[
        "payload"
    ][
        "body"
    ] == "Hello"