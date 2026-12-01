from datetime import UTC, datetime

from fastapi import HTTPException

from app.db.compat import dict_conds
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.commercial import service_entitlements
from app.db.tables.sla import nullable_set, sla_entitlement_decisions, sla_entitlement_policies
from app.modules.devops.service import serialize


async def create_policy(
    payload,
    actor_id: str,
):
    now = datetime.now(UTC)

    return serialize(
        await q.upsert(
            await current_pg(),
            sla_entitlement_policies,
            match={
                "key":
                    payload.key.upper(),
            },
            **nullable_set(sla_entitlement_policies, {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "allowed_priorities": [
                    value.upper()
                    for value in payload.allowed_priorities
                ],
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            }),
            set_on_insert={
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        )
    ) or {}


async def resolve_entitlement(
    *,
    customer_organization_id: str | None,
    user_id: str | None,
    requested_priority: str | None,
    service_key: str | None = None,
    enforce: bool = True,
):
    query = {
        "active":
            True,
        "$or": [],
    }

    if customer_organization_id:
        query[
            "$or"
        ].append(
            {
                "customer_organization_id":
                    customer_organization_id
            }
        )

    if user_id:
        query[
            "$or"
        ].append(
            {
                "user_id":
                    user_id
            }
        )

    if not query[
        "$or"
    ]:
        if enforce:
            raise HTTPException(
                status_code=403,
                detail="No customer identity available for entitlement evaluation",
            )

        return {
            "entitled":
                False,
            "reason":
                "identity_missing",
        }

    entitlements = await q.find(await current_pg(), service_entitlements, *dict_conds(service_entitlements, query), limit=1000)

    now = datetime.now(UTC)

    def parse_date(
        value,
    ):
        if isinstance(
            value,
            datetime,
        ):
            parsed = value
        elif value:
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
        else:
            return None

        if parsed.tzinfo is None:
            parsed = parsed.replace(
                tzinfo=UTC
            )

        return parsed.astimezone(
            UTC
        )

    rank = {
        "standard":
            1,
        "priority":
            2,
        "premium":
            3,
        "critical":
            4,
    }

    valid_entitlements = []

    for entitlement in entitlements:
        valid_from = parse_date(
            entitlement.get(
                "valid_from"
            )
        )

        valid_until = parse_date(
            entitlement.get(
                "valid_until"
            )
        )

        if valid_from and now < valid_from:
            continue

        if valid_until and now > valid_until:
            continue

        services = {
            str(
                value
            ).upper()
            for value in entitlement.get(
                "service_keys",
                [],
            )
        }

        if (
            service_key
            and
            services
            and
            service_key.upper()
            not in services
        ):
            continue

        valid_entitlements.append(
            entitlement
        )

    valid_entitlements.sort(
        key=lambda item: rank.get(
            str(
                item.get(
                    "support_level",
                    "standard",
                )
            ).lower(),
            0,
        ),
        reverse=True,
    )

    selected = (
        valid_entitlements[
            0
        ]
        if valid_entitlements
        else None
    )

    if selected is None:
        if enforce:
            raise HTTPException(
                status_code=403,
                detail="No active service entitlement covers this request",
            )

        return {
            "entitled":
                False,
            "reason":
                "entitlement_missing",
        }

    support_level = selected.get(
        "support_level",
        "standard",
    )

    policy = await q.get(
        await current_pg(),
        sla_entitlement_policies,
        sla_entitlement_policies.c.support_level == support_level,
        sla_entitlement_policies.c.active.is_(True),
        order_by=sla_entitlement_policies.c.updated_at.desc().nulls_last(),
    )

    priority = (
        requested_priority.upper()
        if requested_priority
        else "P4"
    )

    if policy:
        allowed = {
            value.upper()
            for value in policy.get(
                "allowed_priorities",
                [],
            )
        }

        if (
            allowed
            and
            priority
            not in allowed
        ):
            if policy.get(
                "enforce_entitlement",
                True,
            ):
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"Priority {priority} is not included "
                        f"in {support_level} entitlement"
                    ),
                )

    decision = {
        "entitled":
            True,
        "entitlement_key":
            selected.get(
                "key"
            ),
        "support_level":
            support_level,
        "priority":
            priority,
        "response_multiplier": (
            float(
                policy.get(
                    "response_multiplier",
                    1.0,
                )
            )
            if policy
            else 1.0
        ),
        "resolution_multiplier": (
            float(
                policy.get(
                    "resolution_multiplier",
                    1.0,
                )
            )
            if policy
            else 1.0
        ),
        "after_hours": (
            bool(
                policy.get(
                    "after_hours",
                    False,
                )
            )
            if policy
            else False
        ),
        "evaluated_at":
            now,
    }

    await q.insert(
        await current_pg(),
        sla_entitlement_decisions,
        {
            **decision,
            "customer_organization_id":
                customer_organization_id,
            "user_id":
                user_id,
            "service_key":
                service_key,
            "created_at":
                now,
        }
    )

    return decision


# ensure_indexes: sla_entitlement_policies / sla_entitlement_decisions indexes are defined in
# app/db/tables/sla.py (PostgreSQL).
