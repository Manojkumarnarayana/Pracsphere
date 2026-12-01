from datetime import datetime, timezone
from decimal import Decimal

from app.marketing.spend_metrics.models import (
    MarketingFxRate,
    MarketingMetricAlert,
    MarketingMetricSchedule,
    MarketingMetricSyncRun,
    PlatformMetricRecord,
    SpendReconciliationCheck,
)
from app.marketing.spend_metrics.service import (
    computed_cpc,
    computed_ctr,
    currency_code,
    next_daily_run,
)


def test_spend_metric_tables():

    assert (
        MarketingFxRate.__tablename__
        == "marketing_fx_rates"
    )

    assert (
        PlatformMetricRecord.__tablename__
        == "platform_metric_records"
    )

    assert (
        MarketingMetricSchedule.__tablename__
        == "marketing_metric_schedules"
    )

    assert (
        MarketingMetricSyncRun.__tablename__
        == "marketing_metric_sync_runs"
    )

    assert (
        MarketingMetricAlert.__tablename__
        == "marketing_metric_alerts"
    )

    assert (
        SpendReconciliationCheck.__tablename__
        == "spend_reconciliation_checks"
    )


def test_currency_code():

    assert currency_code(
        " usd "
    ) == "USD"


def test_metric_enrichment():

    assert computed_ctr(
        25,
        1000,
    ) == Decimal(
        "2.500000"
    )

    assert computed_cpc(
        Decimal(
            "100"
        ),
        25,
    ) == Decimal(
        "4.0000"
    )


def test_next_daily_run():

    now = datetime(
        2026,
        8,
        24,
        1,
        0,
        tzinfo=timezone.utc,
    )

    result = next_daily_run(
        2,
        now=now,
    )

    assert result.hour == 2

    assert result.date() == now.date()