from collections import defaultdict
from datetime import UTC, datetime, timedelta

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.account_360 import billing_invoices, survey_responses
from app.db.tables.commercial import service_contracts
from app.db.tables.records import records
from app.db.tables.revenue_forecasting import renewal_forecasts, revenue_forecasts
from app.platform.records.repository import count_docs


def _parse_date(value):
    if isinstance(
        value,
        datetime,
    ):
        if value.tzinfo is None:
            return value.replace(
                tzinfo=UTC
            )

        return value.astimezone(
            UTC
        )

    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(
                value
            ).replace(
                "Z",
                "+00:00",
            )
        )
    except ValueError:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(
            tzinfo=UTC
        )

    return parsed.astimezone(
        UTC
    )


async def revenue_forecast(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    invoices = await q.find(pg, billing_invoices, *conds(billing_invoices, {
            "currency":
                payload.currency,
            "status": {
                "$in": [
                    "issued",
                    "paid",
                    "overdue",
                ]
            },
        }), order_by=order(billing_invoices, [("created_at", -1)]), limit=50000)

    monthly = defaultdict(
        float
    )

    for invoice in invoices:
        created_at = _parse_date(
            invoice.get(
                "created_at"
            )
        )

        if created_at is None:
            continue

        key = created_at.strftime(
            "%Y-%m"
        )

        monthly[
            key
        ] += float(
            invoice.get(
                "total_amount",
                0,
            )
        )

    history = [
        value
        for _, value in sorted(
            monthly.items()
        )[
            -6:
        ]
    ]

    baseline = (
        sum(
            history
        )
        /
        max(
            1,
            len(
                history
            ),
        )
    )

    growth = 0.0

    if len(
        history
    ) >= 2 and history[
        -2
    ]:
        growth = (
            history[
                -1
            ]
            -
            history[
                -2
            ]
        ) / history[
            -2
        ]

        growth = max(
            -0.25,
            min(
                0.25,
                growth,
            ),
        )

    forecast = []

    current = baseline

    for month in range(
        1,
        payload.horizon_months
        +
        1
    ):
        current = max(
            0.0,
            current
            *
            (
                1.0
                +
                growth
            ),
        )

        forecast.append(
            {
                "month_offset":
                    month,
                "forecast_amount":
                    current,
            }
        )

    result = await q.insert(pg, revenue_forecasts, {
            "currency":
                payload.currency,
            "horizon_months":
                payload.horizon_months,
            "baseline_monthly":
                baseline,
            "growth_assumption":
                growth,
            "forecast":
                forecast,
            "generated_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, revenue_forecasts, *conds(revenue_forecasts, {
                "_id":
                    result["_id"]
            }))
    ) or {}


async def renewal_forecast(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    horizon = (
        now
        +
        timedelta(
            days=
                payload.horizon_days
        )
    )

    contracts = await q.find(pg, service_contracts, service_contracts.c.status == "active", limit=50000)

    rows = []

    for contract in contracts:
        end_date = _parse_date(
            contract.get(
                "end_date"
            )
        )

        if (
            end_date is None
            or
            end_date
            <
            now
            or
            end_date
            >
            horizon
        ):
            continue

        customer_id = contract.get(
            "customer_organization_id"
        )

        recent_surveys = []

        if customer_id:
            recent_surveys = await q.find(pg, survey_responses, *conds(survey_responses, {
                    "customer_organization_id":
                        customer_id
                }), order_by=order(survey_responses, [("submitted_at", -1)]), limit=10)

        scores = [
            float(
                item[
                    "score"
                ]
            )
            for item in recent_surveys
            if isinstance(
                item.get(
                    "score"
                ),
                (
                    int,
                    float,
                ),
            )
        ]

        satisfaction = (
            sum(
                scores
            )
            /
            len(
                scores
            )
            if scores
            else None
        )

        risk = 0.25

        if satisfaction is not None:
            if satisfaction < 3:
                risk += 0.35
            elif satisfaction < 4:
                risk += 0.15
            elif satisfaction >= 4.5:
                risk -= 0.1

        incident_count = await count_docs(
            records.c.record_type == "incident",
            records.c.customer_organization_id == customer_id,
            records.c.created_at >= now - timedelta(days=90),
        )


        if incident_count >= 10:
            risk += 0.2
        elif incident_count >= 5:
            risk += 0.1

        risk = max(
            0.05,
            min(
                0.95,
                risk,
            ),
        )

        rows.append(
            {
                "contract_id":
                    str(
                        contract[
                            "_id"
                        ]
                    ),
                "contract_number":
                    contract.get(
                        "number"
                    ),
                "customer_organization_id":
                    customer_id,
                "end_date":
                    end_date,
                "renewal_probability":
                    1.0
                    -
                    risk,
                "churn_risk":
                    risk,
                "incident_count_90d":
                    incident_count,
                "satisfaction":
                    satisfaction,
            }
        )

    rows.sort(
        key=lambda item: item[
            "churn_risk"
        ],
        reverse=True,
    )

    result = await q.insert(pg, renewal_forecasts, {
            "horizon_days":
                payload.horizon_days,
            "items":
                rows[
                    :5000
                ],
            "total":
                len(
                    rows
                ),
            "generated_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, renewal_forecasts, *conds(renewal_forecasts, {
                "_id":
                    result["_id"]
            }))
    ) or {}

