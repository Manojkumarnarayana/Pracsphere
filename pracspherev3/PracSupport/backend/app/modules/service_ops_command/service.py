from datetime import UTC, datetime
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.service_ops_command import service_ops_command_snapshots, support_escalation_events, support_swarms
from app.db.tables.customer_incident_comms import major_customer_incidents
from app.db.tables.customer_success_actions import customer_success_action_items
from app.db.tables.service_health import service_health_snapshots


async def snapshot():
    pg = await current_pg()
    now = datetime.now(UTC)

    open_escalations = await q.count(pg, support_escalation_events, support_escalation_events.c.state == "open")

    active_swarms = await q.count(pg, support_swarms, support_swarms.c.state.in_([
                    "open",
                    "active",
                ]))

    active_major_incidents = await q.count(pg, major_customer_incidents, major_customer_incidents.c.status.not_in([
                    "resolved",
                    "closed",
                ]))

    unhealthy_services = await q.count(pg, service_health_snapshots, service_health_snapshots.c.status.in_([
                    "degraded",
                    "major_outage",
                    "partial_outage",
                ]))

    open_success_actions = await q.count(pg, customer_success_action_items, customer_success_action_items.c.state == "open")

    payload = {
        "open_escalations":
            open_escalations,
        "active_swarms":
            active_swarms,
        "active_major_incidents":
            active_major_incidents,
        "unhealthy_service_snapshots":
            unhealthy_services,
        "open_customer_success_actions":
            open_success_actions,
        "captured_at":
            now,
    }

    result = await q.insert(pg, service_ops_command_snapshots, payload)

    return {
        **payload,
        "snapshot_id":
            str(
                result["_id"]
            ),
    }

