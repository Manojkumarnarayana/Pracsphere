from datetime import UTC, datetime, timedelta

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.incident_comms_workflow.schema import IncidentCommDraftFromTemplate
from app.modules.incident_comms_workflow.service import draft_from_template
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.major_incident_experience import incident_comm_cadence_events, incident_comm_cadence_policies, major_incident_audience_members, major_incident_audience_segments, support_handoff_acknowledgements, support_handoff_queue, support_handoff_sla_events
from app.db.tables.customer_incident_comms import major_customer_incidents


async def upsert_segment(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, major_incident_audience_segments, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "service_keys": [value.upper() for value in payload.service_keys],
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, major_incident_audience_segments, major_incident_audience_segments.c.key == key)
    ) or {}


async def upsert_member(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    segment_key = payload.segment_key.upper()
    customer_key = payload.customer_key.upper()

    await q.upsert(pg, major_incident_audience_members, match={
            "segment_key": segment_key,
            "customer_key": customer_key,
            "recipient_key": payload.recipient_key,
            "channel": payload.channel,
        }, set_={
                **payload.model_dump(),
                "segment_key": segment_key,
                "customer_key": customer_key,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, major_incident_audience_members, major_incident_audience_members.c.segment_key == segment_key, major_incident_audience_members.c.customer_key == customer_key, major_incident_audience_members.c.recipient_key == payload.recipient_key, major_incident_audience_members.c.channel == payload.channel)
    ) or {}


async def upsert_cadence(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    key = payload.key.upper()

    await q.upsert(pg, incident_comm_cadence_policies, match={"key": key}, set_={
                **payload.model_dump(),
                "key": key,
                "template_key": payload.template_key.upper(),
                "audience_segment_key": (
                    payload.audience_segment_key.upper()
                    if payload.audience_segment_key
                    else None
                ),
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, incident_comm_cadence_policies, incident_comm_cadence_policies.c.key == key)
    ) or {}


async def acknowledge_handoff(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.handoff_id):
        raise HTTPException(status_code=404, detail="Support handoff not found")

    handoff = await q.get(pg, support_handoff_queue, support_handoff_queue.c.id == str(payload.handoff_id))

    if handoff is None:
        raise HTTPException(status_code=404, detail="Support handoff not found")

    now = datetime.now(UTC)

    existing = await q.get(pg, support_handoff_acknowledgements, support_handoff_acknowledgements.c.handoff_id == payload.handoff_id, support_handoff_acknowledgements.c.user_id == payload.user_id)

    if existing:
        return serialize(existing) or {}

    result = await q.insert(pg, support_handoff_acknowledgements, {
            "handoff_id": payload.handoff_id,
            "user_id": payload.user_id,
            "notes": payload.notes,
            "acknowledged_by": actor_id,
            "acknowledged_at": now,
        })

    due_at = handoff.get("due_at")
    breached = bool(due_at and now > due_at)

    await q.insert(pg, support_handoff_sla_events, {
            "handoff_id": payload.handoff_id,
            "event_type": "acknowledged",
            "breached": breached,
            "due_at": due_at,
            "acknowledged_at": now,
            "created_at": now,
        })

    return {
        "acknowledgement_id": str(result["_id"]),
        "handoff_id": payload.handoff_id,
        "breached": breached,
    }


async def process_handoff_sla():
    pg = await current_pg()
    now = datetime.now(UTC)

    rows = await q.find(pg, support_handoff_queue, support_handoff_queue.c.state.in_(["queued", "overdue"]), support_handoff_queue.c.due_at <= now, limit=500)

    created = 0

    for row in rows:
        handoff_id = str(row["_id"])

        existing = await q.get(pg, support_handoff_sla_events, support_handoff_sla_events.c.handoff_id == handoff_id, support_handoff_sla_events.c.event_type == "continuity_sla_breached")

        if existing:
            continue

        acknowledgement = await q.get(pg, support_handoff_acknowledgements, support_handoff_acknowledgements.c.handoff_id == handoff_id)

        if acknowledgement:
            continue

        await q.insert(pg, support_handoff_sla_events, {
                "handoff_id": handoff_id,
                "event_type": "continuity_sla_breached",
                "due_at": row.get("due_at"),
                "created_at": now,
            })

        created += 1

    return created


async def process_comm_cadence():
    pg = await current_pg()
    now = datetime.now(UTC)

    policies = await q.find(pg, incident_comm_cadence_policies, incident_comm_cadence_policies.c.active == True, limit=1000)

    active_incidents = await q.find(pg, major_customer_incidents, major_customer_incidents.c.status.not_in(["resolved", "closed"]), limit=1000)

    created = 0

    for major in active_incidents:
        severity = str(major.get("severity", "major"))

        matching = [
            policy
            for policy in policies
            if policy.get("severity") == severity
        ]

        for policy in matching:
            major_id = str(major["_id"])

            last = await q.get(pg, incident_comm_cadence_events, incident_comm_cadence_events.c.major_incident_id == major_id, incident_comm_cadence_events.c.policy_key == policy["key"], order_by=incident_comm_cadence_events.c.created_at.desc().nulls_last())

            interval = timedelta(
                minutes=int(policy["interval_minutes"])
            )

            if last and now - last["created_at"] < interval:
                continue

            event = {
                "major_incident_id": major_id,
                "policy_key": policy["key"],
                "event_type": "cadence_due",
                "created_at": now,
            }

            if policy.get("auto_draft"):
                draft = await draft_from_template(
                    IncidentCommDraftFromTemplate(
                        major_incident_id=major_id,
                        template_key=policy["template_key"],
                        audience=policy.get("audience_segment_key") or "affected_customers",
                    ),
                    "system-cadence-worker",
                )

                event["draft_message_id"] = draft["message_id"]
                event["approval_id"] = draft["approval_id"]
                event["event_type"] = "approval_gated_draft_created"

            await q.insert(pg, incident_comm_cadence_events, event)
            created += 1

    return created


async def summary():
    pg = await current_pg()
    segments = await q.find(pg, major_incident_audience_segments, major_incident_audience_segments.c.active == True, order_by=major_incident_audience_segments.c.name.asc().nulls_first(), limit=1000)

    cadence = await q.find(pg, incident_comm_cadence_policies, incident_comm_cadence_policies.c.active == True, order_by=incident_comm_cadence_policies.c.name.asc().nulls_first(), limit=1000)

    breaches = await q.find(pg, support_handoff_sla_events, support_handoff_sla_events.c.event_type == "continuity_sla_breached", order_by=support_handoff_sla_events.c.created_at.desc().nulls_last(), limit=100)

    return {
        "audience_segments": [serialize(row) or {} for row in segments],
        "cadence_policies": [serialize(row) or {} for row in cadence],
        "handoff_sla_breaches": [serialize(row) or {} for row in breaches],
    }

