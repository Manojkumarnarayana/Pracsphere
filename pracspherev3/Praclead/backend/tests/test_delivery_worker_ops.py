from app.marketing.delivery_ops.models import (
    DeliveryDeadLetter,
    DeliveryOpsAuditEvent,
    DeliveryProviderRuntimeState,
    DeliverySlaSnapshot,
    DeliveryTestRun,
    DeliveryWorkerPolicy,
    DeliveryWorkerRun,
)
from app.marketing.delivery_ops.service import (
    mask_destination,
    percentile_95,
    retry_delay_seconds,
)


class Policy:
    base_backoff_seconds = 30
    backoff_multiplier = 2
    max_backoff_seconds = 3600


def test_delivery_ops_tables():

    assert (
        DeliveryWorkerPolicy.__tablename__
        == "delivery_worker_policies"
    )

    assert (
        DeliveryProviderRuntimeState.__tablename__
        == "delivery_provider_runtime_states"
    )

    assert (
        DeliveryDeadLetter.__tablename__
        == "delivery_dead_letters"
    )

    assert (
        DeliveryWorkerRun.__tablename__
        == "delivery_worker_runs"
    )

    assert (
        DeliverySlaSnapshot.__tablename__
        == "delivery_sla_snapshots"
    )

    assert (
        DeliveryTestRun.__tablename__
        == "delivery_test_runs"
    )

    assert (
        DeliveryOpsAuditEvent.__tablename__
        == "delivery_ops_audit_events"
    )


def test_retry_backoff():

    assert retry_delay_seconds(
        attempt_count=1,
        policy=Policy(),
    ) == 30

    assert retry_delay_seconds(
        attempt_count=2,
        policy=Policy(),
    ) == 60

    assert retry_delay_seconds(
        attempt_count=20,
        policy=Policy(),
    ) == 3600


def test_destination_masking():

    assert mask_destination(
        "person@example.com"
    ).endswith(
        "@example.com"
    )

    assert mask_destination(
        "919876543210"
    ).endswith(
        "3210"
    )


def test_percentile():

    assert percentile_95(
        [
            1,
            2,
            3,
            4,
            5,
        ]
    ) == 5.0