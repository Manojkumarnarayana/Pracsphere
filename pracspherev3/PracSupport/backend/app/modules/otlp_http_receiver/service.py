import os
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.modules.observability_adapters.schema import ObservabilityEventIngest
from app.modules.observability_adapters.service import ingest as ingest_adapter
from app.db import query as q
from sqlalchemy.exc import IntegrityError
from app.db.engine import current_pg
from app.db.tables.otlp_http_receiver import otlp_http_events, otlp_rate_limit_buckets
from app.db.tables.observability_receiver import observability_receiver_profiles


async def upsert_profile(payload, actor_id: str):
    pg = await current_pg()
    key = payload.key.upper()
    now = datetime.now(UTC)

    await q.upsert(pg, observability_receiver_profiles, match={"key": key}, set_={
                "key": key,
                "name": "OTLP HTTP " + key,
                "source": "otel",
                "secret_env_var": "PRACSUPPORT_OTLP_HTTP_SECRET",
                "active": payload.active,
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    await q.upsert(pg, otlp_rate_limit_buckets, match={
            "profile_key": key,
            "bucket_type": "configuration",
        }, set_={
                "source_key": payload.source_key.upper(),
                "maximum_events_per_minute": payload.maximum_events_per_minute,
                "updated_at": now,
            }, set_on_insert={
                "created_at": now,
            })

    return {
        "key": key,
        "source_key": payload.source_key.upper(),
        "maximum_events_per_minute": payload.maximum_events_per_minute,
        "active": payload.active,
    }


async def _check_rate_limit(profile_key: str):
    pg = await current_pg()
    config = await q.get(pg, otlp_rate_limit_buckets, otlp_rate_limit_buckets.c.profile_key == profile_key, otlp_rate_limit_buckets.c.bucket_type == "configuration")

    maximum = int(
        config.get("maximum_events_per_minute", 600)
        if config
        else 600
    )

    now = datetime.now(UTC)
    minute = now.replace(second=0, microsecond=0)

    match = {"profile_key": profile_key, "bucket_type": "runtime", "bucket_start": minute}
    try:
        async with pg.begin_nested():
            bucket = await q.upsert(pg, otlp_rate_limit_buckets, match=match, set_on_insert={"created_at": now}, inc={"count": 1})
    except IntegrityError:  # a concurrent request created this minute's bucket first: just count into it
        bucket = await q.update_one(
            pg, otlp_rate_limit_buckets,
            otlp_rate_limit_buckets.c.profile_key == profile_key,
            otlp_rate_limit_buckets.c.bucket_type == "runtime",
            otlp_rate_limit_buckets.c.bucket_start == minute,
            inc={"count": 1},
        )

    count = int(bucket.get("count", 0))

    if count > maximum:
        raise HTTPException(
            status_code=429,
            detail="OTLP source rate limit exceeded",
        )

    return count, maximum


def _attributes(resource):
    values = {}

    for item in resource.get("attributes", []):
        key = item.get("key")
        value = item.get("value", {})

        if not key:
            continue

        scalar = (
            value.get("stringValue")
            or value.get("intValue")
            or value.get("doubleValue")
            or value.get("boolValue")
        )

        values[key] = scalar

    return values


def _extract_events(payload):
    events = []

    for resource_log in payload.resourceLogs:
        resource_attributes = _attributes(
            resource_log.get("resource", {})
        )

        service_key = (
            resource_attributes.get("service.name")
            or resource_attributes.get("service.namespace")
            or "UNKNOWN-SERVICE"
        )

        for scope_log in resource_log.get("scopeLogs", []):
            for record in scope_log.get("logRecords", []):
                body = record.get("body", {})
                message = (
                    body.get("stringValue")
                    or str(body)
                )

                events.append(
                    {
                        "service_key": str(service_key),
                        "event_type": "otlp.log",
                        "title": message[:1000],
                        "description": message[:20000],
                        "severity": record.get("severityText"),
                        "attributes": {
                            **resource_attributes,
                            **_attributes({"attributes": record.get("attributes", [])}),
                        },
                    }
                )

    for resource_span in payload.resourceSpans:
        resource_attributes = _attributes(
            resource_span.get("resource", {})
        )

        service_key = (
            resource_attributes.get("service.name")
            or resource_attributes.get("service.namespace")
            or "UNKNOWN-SERVICE"
        )

        for scope_span in resource_span.get("scopeSpans", []):
            for span in scope_span.get("spans", []):
                events.append(
                    {
                        "service_key": str(service_key),
                        "event_type": "otlp.span",
                        "title": str(span.get("name") or "span"),
                        "description": str(span.get("status") or ""),
                        "severity": None,
                        "attributes": {
                            **resource_attributes,
                            **_attributes({"attributes": span.get("attributes", [])}),
                        },
                    }
                )

    for resource_metric in payload.resourceMetrics:
        resource_attributes = _attributes(
            resource_metric.get("resource", {})
        )

        service_key = (
            resource_attributes.get("service.name")
            or resource_attributes.get("service.namespace")
            or "UNKNOWN-SERVICE"
        )

        for scope_metric in resource_metric.get("scopeMetrics", []):
            for metric in scope_metric.get("metrics", []):
                events.append(
                    {
                        "service_key": str(service_key),
                        "event_type": "otlp.metric",
                        "title": str(metric.get("name") or "metric"),
                        "description": str(metric.get("description") or ""),
                        "severity": None,
                        "attributes": resource_attributes,
                    }
                )

    return events


async def ingest_otlp(profile_key: str, payload, actor_id: str):
    pg = await current_pg()
    key = profile_key.upper()

    profile = await q.get(pg, observability_receiver_profiles, observability_receiver_profiles.c.key == key, observability_receiver_profiles.c.active == True)

    if profile is None:
        raise HTTPException(
            status_code=409,
            detail="OTLP HTTP receiver profile is not active",
        )

    await _check_rate_limit(key)

    events = _extract_events(payload)
    now = datetime.now(UTC)
    accepted = 0

    for event in events[:5000]:
        record = await q.insert(pg, otlp_http_events, {
                "profile_key": key,
                **event,
                "created_by": actor_id,
                "created_at": now,
            })

        await ingest_adapter(
            ObservabilityEventIngest(
                source="otel",
                event_type=event["event_type"],
                external_event_id=str(record["_id"]),
                service_key=event["service_key"],
                severity=event.get("severity"),
                title=event.get("title"),
                description=event.get("description"),
                attributes=event.get("attributes", {}),
            ),
            actor_id,
        )

        accepted += 1

    return {
        "profile_key": key,
        "accepted_events": accepted,
        "state": "accepted",
    }


async def summary():
    pg = await current_pg()
    events = await q.find(pg, otlp_http_events, order_by=otlp_http_events.c.created_at.desc().nulls_last(), limit=200)

    buckets = await q.find(pg, otlp_rate_limit_buckets, otlp_rate_limit_buckets.c.bucket_type == "runtime", order_by=otlp_rate_limit_buckets.c.bucket_start.desc().nulls_last(), limit=100)

    return {
        "events": [serialize(row) or {} for row in events],
        "rate_limit_buckets": [serialize(row) or {} for row in buckets],
    }

