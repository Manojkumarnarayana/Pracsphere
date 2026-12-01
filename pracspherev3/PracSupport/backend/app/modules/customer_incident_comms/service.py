from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.customer_incident_comms import customer_incident_message_events, major_customer_incidents
from app.db.tables.communication_orchestration import customer_incident_messages


async def create_message(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        payload.major_incident_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Major customer incident not found",
        )

    major = await q.get(pg, major_customer_incidents, major_customer_incidents.c.id == str(payload.major_incident_id))

    if major is None:
        raise HTTPException(
            status_code=404,
            detail="Major customer incident not found",
        )

    now = datetime.now(UTC)

    result = await q.insert(pg, customer_incident_messages, {
            **payload.model_dump(),
            "state":
                "draft",
            "created_by":
                actor_id,
            "created_at":
                now,
            "updated_at":
                now,
        })

    await q.insert(pg, customer_incident_message_events, {
            "message_id":
                str(
                    result["_id"]
                ),
            "event_type":
                "draft_created",
            "actor_id":
                actor_id,
            "created_at":
                now,
        })

    return {
        "message_id":
            str(
                result["_id"]
            ),
        "state":
            "draft",
    }


async def publish_message(message_id: str, actor_id: str):
    pg = await current_pg()
    if not is_object_id(
        message_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Customer incident message not found",
        )

    now = datetime.now(UTC)

    message = await q.get(pg, customer_incident_messages, customer_incident_messages.c.id == str(message_id))

    if message is None:
        raise HTTPException(
            status_code=404,
            detail="Customer incident message not found",
        )

    await q.update_one(pg, customer_incident_messages, customer_incident_messages.c.id == str(message[
                    "_id"
                ]), set_={
                "state":
                    "published",
                "published_by":
                    actor_id,
                "published_at":
                    now,
                "updated_at":
                    now,
            })

    await q.insert(pg, customer_incident_message_events, {
            "message_id":
                message_id,
            "event_type":
                "published",
            "actor_id":
                actor_id,
            "created_at":
                now,
        })

    return {
        "message_id":
            message_id,
        "state":
            "published",
    }


async def recent_messages():
    pg = await current_pg()
    rows = await q.find(pg, customer_incident_messages, order_by=customer_incident_messages.c.created_at.desc().nulls_last(), limit=200)

    return {
        "items": [
            serialize(
                row
            )
            or
            {}
            for row in rows
        ],
        "total":
            len(
                rows
            ),
    }

