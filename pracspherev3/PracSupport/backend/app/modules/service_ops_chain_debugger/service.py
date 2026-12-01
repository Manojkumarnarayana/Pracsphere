from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.service_ops_chain_safety.service import _would_loop
from app.modules.service_ops_rule_governance.service import should_suppress
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order
from app.db.tables.service_ops_chain_debugger import (
    service_ops_chain_debug_events,
    service_ops_chain_simulations,
    service_ops_event_rules,
    service_ops_rule_chains,
)


def _matches(rule, event):
    types = rule.get("event_types", [])
    categories = rule.get("categories", [])
    services = rule.get("service_keys", [])

    if types and event.get("event_type") not in types:
        return False

    if categories and event.get("category") not in categories:
        return False

    if services and event.get("service_key") not in services:
        return False

    return True


async def simulate(payload, actor_id: str):
    pg = await current_pg()
    key = payload.chain_key.upper()

    chain = await q.get(pg, service_ops_rule_chains, *conds(service_ops_rule_chains, {"key": key, "active": True}))

    if chain is None:
        raise HTTPException(status_code=404, detail="Service Operations rule chain not found")

    source = await q.get(pg, service_ops_event_rules, *conds(service_ops_event_rules, {"key": chain["source_rule_key"], "active": True}))

    target = await q.get(pg, service_ops_event_rules, *conds(service_ops_event_rules, {"key": chain["target_rule_key"], "active": True}))

    if source is None or target is None:
        raise HTTPException(status_code=409, detail="Rule chain source or target rule is unavailable")

    event = {
        "event_type": payload.event_type,
        "category": payload.category,
        "service_key": payload.service_key.upper() if payload.service_key else None,
    }

    source_matches = _matches(source, event)
    suppressed = await should_suppress(source, event) if source_matches else False
    loop = await _would_loop(key)

    steps = [
        {
            "step": "source_rule_match",
            "rule_key": source["key"],
            "result": source_matches,
        },
        {
            "step": "suppression_check",
            "result": suppressed,
        },
        {
            "step": "loop_check",
            "result": loop,
        },
        {
            "step": "target_rule",
            "rule_key": target["key"],
            "action": target.get("action"),
            "would_execute": bool(source_matches and not suppressed and not loop),
        },
    ]

    now = datetime.now(UTC)

    result = await q.insert(pg, service_ops_chain_simulations, {
            "chain_key": key,
            "event": event,
            "steps": steps,
            "simulation_only": True,
            "created_by": actor_id,
            "created_at": now,
        })

    for step in steps:
        await q.insert(pg, service_ops_chain_debug_events, {
                "simulation_id": str(result["_id"]),
                "chain_key": key,
                **step,
                "created_at": now,
            })

    return {
        "simulation_id": str(result["_id"]),
        "simulation_only": True,
        "steps": steps,
    }


async def summary():
    pg = await current_pg()
    simulations = await q.find(pg, service_ops_chain_simulations, *conds(service_ops_chain_simulations, {}), order_by=order(service_ops_chain_simulations, [("created_at", -1)]), limit=100)

    events = await q.find(pg, service_ops_chain_debug_events, *conds(service_ops_chain_debug_events, {}), order_by=order(service_ops_chain_debug_events, [("created_at", -1)]), limit=300)

    return {
        "simulations": [serialize(r) or {} for r in simulations],
        "events": [serialize(r) or {} for r in events],
    }

