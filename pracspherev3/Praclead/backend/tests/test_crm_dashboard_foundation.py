from datetime import date

from app.crm.dashboard.service import (
    percentage,
    pretty_label,
    resolve_period,
)


def test_dashboard_percentage():
    assert (
        percentage(
            25,
            100,
        )
        == 25.0
    )

    assert (
        percentage(
            1,
            0,
        )
        == 0.0
    )


def test_dashboard_pretty_label():
    assert (
        pretty_label(
            "sales-qualified"
        )
        == "Sales Qualified"
    )

    assert (
        pretty_label(
            "proposal_sent"
        )
        == "Proposal Sent"
    )


def test_dashboard_period():
    (
        period_from,
        period_to,
        start,
        end,
    ) = resolve_period(
        date_from=date(
            2026,
            8,
            1,
        ),
        date_to=date(
            2026,
            8,
            24,
        ),
    )

    assert str(
        period_from
    ) == "2026-08-01"

    assert str(
        period_to
    ) == "2026-08-24"

    assert start < end