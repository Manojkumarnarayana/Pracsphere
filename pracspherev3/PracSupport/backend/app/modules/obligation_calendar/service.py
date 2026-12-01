import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.modules.devops.service import serialize
from app.modules.tenancy.scope import require_tenant
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.obligation_calendar import holiday_calendar_dates, holiday_calendars, obligation_audit_chain_exports, obligation_audit_exports, recurrence_exceptions, recurring_obligation_instances


def _parse(value: str):
    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)

    return dt.astimezone(UTC)


async def upsert_calendar(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    await q.upsert(pg, holiday_calendars, match={"key": key}, set_={
                "key": key,
                "name": payload.name,
                "active": payload.active,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    await q.delete(pg, holiday_calendar_dates, holiday_calendar_dates.c.calendar_key == key)

    for value in payload.dates:
        date_value = _parse(value)

        await q.insert(pg, holiday_calendar_dates, {
                "calendar_key": key,
                "date": date_value,
                "created_by": actor_id,
                "created_at": now,
            })

    return {
        "key": key,
        "date_count": len(payload.dates),
        "active": payload.active,
    }


async def create_exception(payload, actor_id: str):
    pg = await current_pg()
    original = _parse(payload.original_due_at)
    replacement = (
        _parse(payload.replacement_due_at)
        if payload.replacement_due_at
        else None
    )

    if payload.action in {"defer", "reschedule"} and replacement is None:
        raise ValueError("replacement_due_at is required for defer/reschedule")

    now = datetime.now(UTC)

    result = await q.insert(pg, recurrence_exceptions, {
            **payload.model_dump(),
            "rule_key": payload.rule_key.upper(),
            "original_due_at": original,
            "replacement_due_at": replacement,
            "state": "active",
            "created_by": actor_id,
            "created_at": now,
        })

    return serialize(
        await q.get(pg, recurrence_exceptions, recurrence_exceptions.c.id == str(result["_id"]))
    ) or {}


async def apply_calendar_adjustment(
    due_at: datetime,
    calendar_key: str | None,
):
    pg = await current_pg()
    if not calendar_key:
        return due_at

    dates = await q.find(pg, holiday_calendar_dates, holiday_calendar_dates.c.calendar_key == calendar_key.upper(), limit=1000)

    holiday_days = {
        row["date"].date()
        for row in dates
    }

    adjusted = due_at

    while adjusted.weekday() >= 5 or adjusted.date() in holiday_days:
        adjusted = adjusted + timedelta(days=1)

    return adjusted


async def chained_export(contract_id: str, actor_id: str):
    pg = await current_pg()
    principal = require_tenant()

    exports = await q.find(pg, obligation_audit_exports, obligation_audit_exports.c.contract_id == contract_id, order_by=obligation_audit_exports.c.created_at.asc().nulls_first(), limit=100000)

    instances = await q.find(pg, recurring_obligation_instances, recurring_obligation_instances.c.contract_id == contract_id, order_by=recurring_obligation_instances.c.created_at.asc().nulls_first(), limit=100000)

    previous_hash = "0" * 64
    chain = []

    for index, row in enumerate(instances, start=1):
        payload = json.dumps(
            serialize(row) or {},
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )

        current = hashlib.sha256(
            (
                previous_hash
                +
                payload
            ).encode("utf-8")
        ).hexdigest()

        chain.append(
            {
                "sequence": index,
                "previous_hash": previous_hash,
                "record_hash": current,
                "record_id": str(row["_id"]),
            }
        )

        previous_hash = current

    envelope = {
        "tenant_key": principal.tenant_key,
        "contract_id": contract_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "prior_exports": [
            serialize(row) or {}
            for row in exports
        ],
        "chain": chain,
        "root_hash": previous_hash,
    }

    content = json.dumps(
        envelope,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
        default=str,
    ).encode("utf-8")

    document_hash = hashlib.sha256(
        content
    ).hexdigest()

    root = Path(
        os.getenv(
            "PRACSUPPORT_OBLIGATION_CHAIN_ROOT",
            "data/obligation-audit-chain",
        )
    ) / principal.tenant_key

    root.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = root / (
        "contract-"
        +
        contract_id
        +
        "-"
        +
        datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        +
        ".json"
    )

    path.write_bytes(content)

    result = await q.insert(pg, obligation_audit_chain_exports, {
            "contract_id": contract_id,
            "file_path": str(path),
            "sha256": document_hash,
            "root_hash": previous_hash,
            "record_count": len(chain),
            "created_by": actor_id,
            "created_at": datetime.now(UTC),
        })

    return {
        "export_id": str(result["_id"]),
        "file_path": str(path),
        "sha256": document_hash,
        "root_hash": previous_hash,
        "record_count": len(chain),
    }

