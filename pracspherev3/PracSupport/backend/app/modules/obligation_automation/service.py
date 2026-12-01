from datetime import UTC, datetime, timedelta

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.notifications import notification_outbox
from app.db.tables.obligation_automation import obligation_breaches, obligation_evidence, obligation_reminders
from app.db.tables.contract_governance import contract_obligation_events, contract_obligations


async def add_evidence(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.obligation_id):
        raise HTTPException(status_code=404, detail="Contract obligation not found")

    obligation = await q.get(pg, contract_obligations, contract_obligations.c.id == str(payload.obligation_id))

    if obligation is None:
        raise HTTPException(status_code=404, detail="Contract obligation not found")

    now = datetime.now(UTC)

    result = await q.insert(pg, obligation_evidence, {
            **payload.model_dump(),
            "created_by": actor_id,
            "created_at": now,
        })

    await q.insert(pg, contract_obligation_events, {
            "obligation_id": payload.obligation_id,
            "event_type": "evidence.added",
            "evidence_id": str(result["_id"]),
            "created_by": actor_id,
            "created_at": now,
        })

    return serialize(
        await q.get(pg, obligation_evidence, obligation_evidence.c.id == str(result["_id"]))
    ) or {}


async def process_obligations():
    pg = await current_pg()
    now = datetime.now(UTC)
    reminder_horizon = now + timedelta(days=14)

    rows = await q.find(pg, contract_obligations, contract_obligations.c.state == "open", contract_obligations.c.due_date.is_not(None), limit=100000)

    reminders = 0
    breaches = 0

    for row in rows:
        due_at = row.get("due_date")

        if due_at is None:
            continue

        obligation_id = str(row["_id"])

        if due_at < now:
            existing_breach = await q.get(pg, obligation_breaches, obligation_breaches.c.obligation_id == obligation_id, obligation_breaches.c.state == "open")

            if existing_breach is None:
                breach = await q.insert(pg, obligation_breaches, {
                        "obligation_id": obligation_id,
                        "contract_id": row.get("contract_id"),
                        "title": row.get("title"),
                        "due_date": due_at,
                        "owner_role": row.get("owner_role"),
                        "state": "open",
                        "created_at": now,
                    })

                await q.insert(await current_pg(), notification_outbox,
                    {
                        "channel": "in_app",
                        "destination": row.get("owner_role", "operations"),
                        "subject": "Contract obligation overdue",
                        "body": (
                            "Obligation overdue: "
                            + str(row.get("title", obligation_id))
                        ),
                        "state": "queued",
                        "source": "obligation_breach",
                        "source_id": str(breach["_id"]),
                        "created_at": now,
                        "updated_at": now,
                    }
                )

                breaches += 1

            continue

        if due_at <= reminder_horizon:
            existing = await q.get(pg, obligation_reminders, obligation_reminders.c.obligation_id == obligation_id, obligation_reminders.c.due_date == due_at)

            if existing:
                continue

            result = await q.insert(pg, obligation_reminders, {
                    "obligation_id": obligation_id,
                    "contract_id": row.get("contract_id"),
                    "title": row.get("title"),
                    "due_date": due_at,
                    "owner_role": row.get("owner_role"),
                    "state": "queued",
                    "created_at": now,
                })

            await q.insert(await current_pg(), notification_outbox,
                {
                    "channel": "in_app",
                    "destination": row.get("owner_role", "operations"),
                    "subject": "Contract obligation due soon",
                    "body": (
                        "Obligation due on "
                        + due_at.isoformat()
                        + ": "
                        + str(row.get("title", obligation_id))
                    ),
                    "state": "queued",
                    "source": "obligation_reminder",
                    "source_id": str(result["_id"]),
                    "created_at": now,
                    "updated_at": now,
                }
            )

            reminders += 1

    return {
        "reminders": reminders,
        "breaches": breaches,
    }

