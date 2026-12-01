from datetime import UTC, datetime

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.customer_incident_portal import customer_incident_portal_entries, customer_incident_portal_timelines
from app.db.tables.incident_audience_control import incident_portal_audience_grants
from app.db.tables.public_status_runtime import public_status_page_profiles, public_status_rate_buckets
from app.db.tables.incident_portal_branding import incident_portal_brand_profiles


async def upsert_page(payload, actor_id: str):
    pg = await current_pg()
    now = datetime.now(UTC)
    await q.upsert(pg, public_status_page_profiles, match=match_of({"slug": payload.slug}), **update_args(public_status_page_profiles, {
            "$set": {
                **payload.model_dump(),
                "customer_key": payload.customer_key.upper(),
                "updated_by": actor_id,
                "updated_at": now,
            },
            "$setOnInsert": {
                "created_by": actor_id,
                "created_at": now,
            },
        }))
    return serialize(
        await q.get(pg, public_status_page_profiles, *conds(public_status_page_profiles, {"slug": payload.slug}))
    ) or {}


async def _rate_limit(slug: str, client_key: str, maximum: int):
    pg = await current_pg()
    now = datetime.now(UTC)
    minute = now.replace(second=0, microsecond=0)

    bucket = await q.upsert(pg, public_status_rate_buckets, match=match_of({
            "slug": slug,
            "client_key": client_key,
            "bucket_start": minute,
        }), **update_args(public_status_rate_buckets, {
            "$inc": {"count": 1},
            "$setOnInsert": {"created_at": now},
        }))

    count = int(bucket.get("count", 0))

    if count > maximum:
        raise HTTPException(status_code=429, detail="Public status rate limit exceeded")


async def public_page(slug: str, client_key: str):
    pg = await current_pg()
    profile = await q.get(pg, public_status_page_profiles, *conds(public_status_page_profiles, {"slug": slug, "active": True}))

    if profile is None:
        raise HTTPException(status_code=404, detail="Public status page not found")

    await _rate_limit(
        slug,
        client_key,
        int(profile["rate_limit_per_minute"]),
    )

    customer_key = profile["customer_key"]

    brand = await q.get(pg, incident_portal_brand_profiles, *conds(incident_portal_brand_profiles, {"customer_key": customer_key, "active": True}))

    timelines = await q.find(pg, customer_incident_portal_timelines, *conds(customer_incident_portal_timelines, {
            "customer_key": customer_key,
            "state": "active",
        }), order_by=order(customer_incident_portal_timelines, [("updated_at", -1)]), limit=100)

    incidents = []

    for timeline in timelines:
        timeline_id = str(timeline["_id"])

        grants = await q.find(pg, incident_portal_audience_grants, *conds(incident_portal_audience_grants, {
                "timeline_id": timeline_id,
                "active": True,
                "principal_type": "public",
            }), limit=100)

        if not grants:
            continue

        entries = await q.find(pg, customer_incident_portal_entries, *conds(customer_incident_portal_entries, {
                "timeline_id": timeline_id,
                "visibility": "customer",
            }), order_by=order(customer_incident_portal_entries, [("created_at", 1)]), limit=500)

        incidents.append(
            {
                "timeline": serialize(timeline) or {},
                "entries": [serialize(row) or {} for row in entries],
            }
        )

    return {
        "page": {
            "slug": profile["slug"],
            "display_name": profile["display_name"],
            "headline": profile.get("headline"),
        },
        "brand": serialize(brand) if brand else None,
        "incidents": incidents,
    }


async def summary():
    pg = await current_pg()
    pages = await q.find(pg, public_status_page_profiles, order_by=order(public_status_page_profiles, [("slug", 1)]), limit=1000)
    buckets = await q.find(pg, public_status_rate_buckets, order_by=order(public_status_rate_buckets, [("bucket_start", -1)]), limit=200)
    return {
        "pages": [serialize(r) or {} for r in pages],
        "rate_buckets": [serialize(r) or {} for r in buckets],
    }

