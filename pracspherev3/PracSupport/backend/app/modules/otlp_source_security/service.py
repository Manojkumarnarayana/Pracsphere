import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import tenancy
from app.db.base import new_id

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.otlp_source_security import otlp_adaptive_rate_profiles, otlp_source_rate_events
from app.db.tables.observability_receiver import observability_receiver_profiles
from app.db.tables.otlp_policy_dashboard import otlp_source_tokens


def _hash_token(value: str):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def create_token(payload, actor_id: str):
    pg = await current_pg()
    profile_key = payload.profile_key.upper()
    source_key = payload.source_key.upper()

    if await q.get(pg, observability_receiver_profiles, observability_receiver_profiles.c.key == profile_key) is None:
        raise HTTPException(status_code=404, detail="OTLP receiver profile not found")

    token = secrets.token_urlsafe(32)
    now = datetime.now(UTC)

    result = await q.insert(pg, otlp_source_tokens, {
            "profile_key": profile_key,
            "source_key": source_key,
            "name": payload.name,
            "token_hash": _hash_token(token),
            "token_prefix": token[:8],
            "active": payload.active,
            "created_by": actor_id,
            "created_at": now,
            "updated_at": now,
        })

    return {
        "token_id": str(result["_id"]),
        "profile_key": profile_key,
        "source_key": source_key,
        "token": token,
        "token_prefix": token[:8],
        "shown_once": True,
    }


async def authenticate(profile_key: str, token: str):
    pg = await current_pg()
    row = await q.get(pg, otlp_source_tokens, otlp_source_tokens.c.profile_key == profile_key.upper(), otlp_source_tokens.c.token_hash == _hash_token(token), otlp_source_tokens.c.active == True)

    if row is None:
        raise HTTPException(status_code=401, detail="Invalid OTLP source token")

    return row


async def upsert_rate_profile(payload, actor_id: str):
    pg = await current_pg()
    if payload.minimum_events_per_minute > payload.baseline_events_per_minute:
        raise HTTPException(
            status_code=422,
            detail="Adaptive minimum rate cannot exceed baseline rate",
        )

    if payload.baseline_events_per_minute > payload.maximum_events_per_minute:
        raise HTTPException(
            status_code=422,
            detail="Adaptive baseline rate cannot exceed maximum rate",
        )

    profile_key = payload.profile_key.upper()
    source_key = payload.source_key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, otlp_adaptive_rate_profiles, match={
            "profile_key": profile_key,
            "source_key": source_key,
        }, set_={
                **payload.model_dump(),
                "profile_key": profile_key,
                "source_key": source_key,
                "current_events_per_minute": payload.baseline_events_per_minute,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, otlp_adaptive_rate_profiles, otlp_adaptive_rate_profiles.c.profile_key == profile_key, otlp_adaptive_rate_profiles.c.source_key == source_key)
    ) or {}


async def enforce_rate(profile_key: str, source_key: str):
    pg = await current_pg()
    profile = await q.get(pg, otlp_adaptive_rate_profiles, otlp_adaptive_rate_profiles.c.profile_key == profile_key.upper(), otlp_adaptive_rate_profiles.c.source_key == source_key.upper(), otlp_adaptive_rate_profiles.c.active == True)

    if profile is None:
        return {"limited": False, "current_limit": None}

    now = datetime.now(UTC)
    minute = now.replace(second=0, microsecond=0)

    # one counter row per (tenant, profile, source, minute); the conflict clause makes the increment atomic
    t = otlp_source_rate_events
    stmt = pg_insert(t).values(**tenancy.stamp(t, {
        "id": new_id(),
        "profile_key": profile_key.upper(),
        "source_key": source_key.upper(),
        "bucket_start": minute,
        "count": 1,
        "created_at": now,
        "data": {},
    }))
    stmt = stmt.on_conflict_do_update(
        index_elements=[t.c.tenant_id, t.c.profile_key, t.c.source_key, t.c.bucket_start],
        set_={"count": t.c.count + 1},
    ).returning(t.c.count)
    count = int((await pg.execute(stmt)).scalar_one())
    current_limit = int(
        profile.get(
            "current_events_per_minute",
            profile["baseline_events_per_minute"],
        )
    )

    if count > current_limit:
        raise HTTPException(
            status_code=429,
            detail="Adaptive OTLP source rate limit exceeded",
        )

    return {
        "limited": True,
        "current_limit": current_limit,
        "count": count,
    }


async def adapt_rates():
    pg = await current_pg()
    profiles = await q.find(pg, otlp_adaptive_rate_profiles, otlp_adaptive_rate_profiles.c.active == True, limit=1000)

    now = datetime.now(UTC)
    cutoff = now - timedelta(minutes=10)
    changed = 0

    for profile in profiles:
        events = await q.find(pg, otlp_source_rate_events, otlp_source_rate_events.c.profile_key == profile["profile_key"], otlp_source_rate_events.c.source_key == profile["source_key"], otlp_source_rate_events.c.bucket_start >= cutoff, limit=100)

        counts = [int(row.get("count", 0)) for row in events]
        average = sum(counts) / len(counts) if counts else 0.0

        current = int(
            profile.get(
                "current_events_per_minute",
                profile["baseline_events_per_minute"],
            )
        )

        step = float(profile["adaptation_step_percent"]) / 100.0
        minimum = int(profile["minimum_events_per_minute"])
        maximum = int(profile["maximum_events_per_minute"])
        baseline = int(profile["baseline_events_per_minute"])
        new_limit = current

        if average >= current * 0.85:
            new_limit = min(
                maximum,
                max(current + 1, int(current * (1 + step))),
            )
        elif average <= current * 0.25 and current > baseline:
            new_limit = max(
                baseline,
                minimum,
                int(current * (1 - step)),
            )

        if new_limit != current:
            await q.update_one(pg, otlp_adaptive_rate_profiles, otlp_adaptive_rate_profiles.c.id == str(profile["_id"]), set_={
                        "current_events_per_minute": new_limit,
                        "last_adapted_at": now,
                        "updated_at": now,
                    })
            changed += 1

    return changed


async def summary():
    pg = await current_pg()
    tokens = await q.find(pg, otlp_source_tokens, order_by=otlp_source_tokens.c.created_at.desc().nulls_last(), limit=200)

    profiles = await q.find(pg, otlp_adaptive_rate_profiles, order_by=otlp_adaptive_rate_profiles.c.updated_at.desc().nulls_last(), limit=200)

    events = await q.find(pg, otlp_source_rate_events, order_by=otlp_source_rate_events.c.bucket_start.desc().nulls_last(), limit=200)

    return {
        "tokens": [serialize(row) or {} for row in tokens],
        "rate_profiles": [serialize(row) or {} for row in profiles],
        "rate_events": [serialize(row) or {} for row in events],
    }

