from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.base import is_object_id
from app.db.engine import current_pg
from app.db.tables.approval_availability import contract_approval_requests
from app.db.tables.commercial import service_contracts
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.contract_governance import (
    contract_approval_policies,
    contract_obligation_events,
    contract_obligations,
)


def _parse(value: str | None):
    if not value:
        return None

    result = datetime.fromisoformat(
        value.replace(
            "Z",
            "+00:00",
        )
    )

    if result.tzinfo is None:
        result = result.replace(
            tzinfo=UTC
        )

    return result.astimezone(
        UTC
    )


async def upsert_policy(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)

    await q.upsert(pg, contract_approval_policies, match=match_of({
            "key":
                payload.key.upper()
        }), **update_args(contract_approval_policies, {
            "$set": {
                **payload.model_dump(),
                "key":
                    payload.key.upper(),
                "updated_by":
                    actor_id,
                "updated_at":
                    now,
            },
            "$setOnInsert": {
                "created_by":
                    actor_id,
                "created_at":
                    now,
            },
        }))

    return serialize(
        await q.get(pg, contract_approval_policies, *conds(contract_approval_policies, {
                "key":
                    payload.key.upper()
            }))
    ) or {}


async def create_approval_request(payload, actor_id: str):
    pg = await current_pg()
    policies = await q.find(pg, contract_approval_policies, *conds(contract_approval_policies, {
            "active":
                True,
            "minimum_value": {
                "$lte":
                    payload.value
            },
        }), order_by=order(contract_approval_policies, [("minimum_value", -1)]), limit=1000)

    selected = None

    for policy in policies:
        maximum = policy.get(
            "maximum_value"
        )

        if maximum is not None and payload.value > float(
            maximum
        ):
            continue

        amendment_types = policy.get(
            "amendment_types",
            [],
        )

        if (
            amendment_types
            and
            payload.amendment_type
            and
            payload.amendment_type
            not in amendment_types
        ):
            continue

        selected = policy
        break

    required_roles = (
        selected.get(
            "required_roles",
            [],
        )
        if selected
        else []
    )

    now = datetime.now(UTC)

    result = await q.insert(pg, contract_approval_requests,
        {
            **payload.model_dump(),
            "policy_key": (
                selected[
                    "key"
                ]
                if selected
                else None
            ),
            "required_roles":
                required_roles,
            "approvals":
                [],
            "state": (
                "pending"
                if required_roles
                else "approved"
            ),
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        }
    )

    return serialize(result) or {}


async def create_obligation(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.contract_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Contract not found",
        )

    contract = await q.get_by_id(pg, service_contracts, payload.contract_id)

    if contract is None:
        raise HTTPException(
            status_code=404,
            detail="Contract not found",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, contract_obligations, {
            **payload.model_dump(),
            "due_date":
                _parse(
                    payload.due_date
                ),
            "state":
                "open",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    obligation_id = str(
        result["_id"]
    )

    await q.insert(pg, contract_obligation_events, {
            "obligation_id":
                obligation_id,
            "event_type":
                "created",
            "created_by":
                actor_id,
            "created_at":
                now,
        })

    return serialize(
        await q.get(pg, contract_obligations, *conds(contract_obligations, {
                "_id":
                    result["_id"]
            }))
    ) or {}

