from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.notifications import notification_outbox
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.service_ops_chain_debugger import service_ops_event_rules, service_ops_rule_chains
from app.db.tables.service_ops_rule_governance import service_ops_event_rule_matches, service_ops_maintenance_windows, service_ops_replay_checkpoints, service_ops_rule_chain_runs, service_ops_rule_suppressions


def _parse(value: str):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)

    return parsed.astimezone(UTC)


async def upsert_window(payload, actor_id: str):
    pg = await current_pg()
    starts_at = _parse(payload.starts_at)
    ends_at = _parse(payload.ends_at)

    if ends_at <= starts_at:
        raise HTTPException(status_code=422, detail="Maintenance window end must be after start")

    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, service_ops_maintenance_windows, match=match_of({"key": key}), **update_args(service_ops_maintenance_windows, {
            "$set": {
                **payload.model_dump(),
                "key": key,
                "starts_at": starts_at,
                "ends_at": ends_at,
                "service_keys": [value.upper() for value in payload.service_keys],
                "rule_keys": [value.upper() for value in payload.rule_keys],
                "updated_by": actor_id,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_by": actor_id,
                "created_at": now,
            },
        }))

    return serialize(
        await q.get(pg, service_ops_maintenance_windows, *conds(service_ops_maintenance_windows, {"key": key}))
    ) or {}


async def upsert_suppression(payload, actor_id: str):
    pg = await current_pg()
    starts_at = _parse(payload.starts_at)
    ends_at = _parse(payload.ends_at)

    if ends_at <= starts_at:
        raise HTTPException(status_code=422, detail="Suppression end must be after start")

    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, service_ops_rule_suppressions, match=match_of({"key": key}), **update_args(service_ops_rule_suppressions, {
            "$set": {
                **payload.model_dump(),
                "key": key,
                "rule_key": payload.rule_key.upper(),
                "service_keys": [value.upper() for value in payload.service_keys],
                "starts_at": starts_at,
                "ends_at": ends_at,
                "updated_by": actor_id,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_by": actor_id,
                "created_at": now,
            },
        }))

    return serialize(
        await q.get(pg, service_ops_rule_suppressions, *conds(service_ops_rule_suppressions, {"key": key}))
    ) or {}


async def upsert_chain(payload, actor_id: str):
    pg = await current_pg()
    source = payload.source_rule_key.upper()
    target = payload.target_rule_key.upper()

    if source == target:
        raise HTTPException(status_code=422, detail="Event rule chain cannot target itself")

    for rule_key in (source, target):
        if await q.get(pg, service_ops_event_rules, *conds(service_ops_event_rules, {
                "key": rule_key,
                "active": True,
            })) is None:
            raise HTTPException(
                status_code=404,
                detail="Service Operations event rule not found: " + rule_key,
            )

    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, service_ops_rule_chains, match=match_of({"key": key}), **update_args(service_ops_rule_chains, {
            "$set": {
                **payload.model_dump(),
                "key": key,
                "source_rule_key": source,
                "target_rule_key": target,
                "updated_by": actor_id,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_by": actor_id,
                "created_at": now,
            },
        }))

    return serialize(
        await q.get(pg, service_ops_rule_chains, *conds(service_ops_rule_chains, {"key": key}))
    ) or {}


async def should_suppress(rule, event):
    pg = await current_pg()
    now = datetime.now(UTC)
    rule_key = str(rule.get("key", "")).upper()
    service_key = str(event.get("service_key") or "").upper()

    windows = await q.find(pg, service_ops_maintenance_windows, *conds(service_ops_maintenance_windows, {
            "active": True,
            "starts_at": {"$lte": now},
            "ends_at": {"$gte": now},
        }), limit=1000)

    for window in windows:
        rule_keys = window.get("rule_keys", [])
        services = window.get("service_keys", [])

        if (
            (not rule_keys or rule_key in rule_keys)
            and
            (not services or service_key in services)
        ):
            return True

    suppressions = await q.find(pg, service_ops_rule_suppressions, *conds(service_ops_rule_suppressions, {
            "active": True,
            "rule_key": rule_key,
            "starts_at": {"$lte": now},
            "ends_at": {"$gte": now},
        }), limit=1000)

    for suppression in suppressions:
        services = suppression.get("service_keys", [])

        if not services or service_key in services:
            return True

    return False


async def process_chains():
    pg = await current_pg()
    chains = await q.find(pg, service_ops_rule_chains, *conds(service_ops_rule_chains, {"active": True}), limit=1000)

    created = 0

    for chain in chains:
        checkpoint_key = "rule-chain:" + chain["key"]

        checkpoint = await q.get(pg, service_ops_replay_checkpoints, *conds(service_ops_replay_checkpoints, {"consumer_key": checkpoint_key}))

        after = int(
            checkpoint.get("last_sequence", 0)
            if checkpoint
            else 0
        )

        matches = await q.find(pg, service_ops_event_rule_matches, *conds(service_ops_event_rule_matches, {
                "rule_key": chain["source_rule_key"],
                "sequence": {"$gt": after},
            }), order_by=order(service_ops_event_rule_matches, [("sequence", 1)]), limit=500)

        last = after

        for match in matches:
            sequence = int(match["sequence"])
            last = max(last, sequence)

            exists = await q.get(pg, service_ops_rule_chain_runs, *conds(service_ops_rule_chain_runs, {
                    "chain_key": chain["key"],
                    "source_match_id": str(match["_id"]),
                }))

            if exists:
                continue

            from app.modules.service_ops_chain_safety.service import allow_chain_run

            event_identity = chain["key"] + ":" + str(match["_id"])

            if not await allow_chain_run(chain, event_identity):
                continue

            target = await q.get(pg, service_ops_event_rules, *conds(service_ops_event_rules, {
                    "key": chain["target_rule_key"],
                    "active": True,
                }))

            if target is None:
                continue

            now = datetime.now(UTC)

            run = await q.insert(pg, service_ops_rule_chain_runs, {
                    "chain_key": chain["key"],
                    "source_match_id": str(match["_id"]),
                    "source_rule_key": chain["source_rule_key"],
                    "target_rule_key": chain["target_rule_key"],
                    "sequence": sequence,
                    "state": "triggered",
                    "created_at": now,
                })

            if target.get("action") in {"notify", "escalate"}:
                await q.insert(await current_pg(), notification_outbox,
                    {
                        "type": "service_ops_rule_chain",
                        "channel": "internal",
                        "recipient_key": target.get("recipient_key", "operations"),
                        "state": "queued",
                        "payload": {
                            "chain_run_id": str(run["_id"]),
                            "chain_key": chain["key"],
                            "source_match_id": str(match["_id"]),
                            "target_rule_key": target["key"],
                            "action": target["action"],
                        },
                        "created_at": now,
                    }
                )

            created += 1

        if last > after:
            now = datetime.now(UTC)

            await q.upsert(pg, service_ops_replay_checkpoints, match=match_of({"consumer_key": checkpoint_key}), **update_args(service_ops_replay_checkpoints, {
                    "$set": {
                        "consumer_key": checkpoint_key,
                        "last_sequence": last,
                        "updated_at": now,
                    },
                    "$setOnInsert": {
                        "created_at": now,
                    },
                }))

    return created


async def summary():
    pg = await current_pg()
    windows = await q.find(pg, service_ops_maintenance_windows, order_by=order(service_ops_maintenance_windows, [("starts_at", -1)]), limit=200)

    suppressions = await q.find(pg, service_ops_rule_suppressions, order_by=order(service_ops_rule_suppressions, [("starts_at", -1)]), limit=200)

    chains = await q.find(pg, service_ops_rule_chains, order_by=order(service_ops_rule_chains, [("name", 1)]), limit=200)

    runs = await q.find(pg, service_ops_rule_chain_runs, order_by=order(service_ops_rule_chain_runs, [("created_at", -1)]), limit=200)

    return {
        "maintenance_windows": [serialize(row) or {} for row in windows],
        "suppressions": [serialize(row) or {} for row in suppressions],
        "chains": [serialize(row) or {} for row in chains],
        "chain_runs": [serialize(row) or {} for row in runs],
    }

