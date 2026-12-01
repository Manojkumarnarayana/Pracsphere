import hashlib
import hmac
import json
import os
from datetime import UTC,datetime
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.modules.observability_adapters.schema import ObservabilityEventIngest
from app.modules.observability_adapters.service import ingest as ingest_adapter
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.observability_receiver import observability_receiver_events, observability_receiver_profiles, observability_signature_failures

async def upsert_profile(payload,actor_id:str):
    pg = await current_pg()
    key=payload.key.upper()
    now=datetime.now(UTC)
    await q.upsert(pg, observability_receiver_profiles, match={"key":key}, set_={**payload.model_dump(),"key":key,"updated_by":actor_id,"updated_at":now}, set_on_insert={"created_by":actor_id,"created_at":now})
    return serialize(await q.get(pg, observability_receiver_profiles, observability_receiver_profiles.c.key == key)) or {}

def _canonical(payload):
    return json.dumps(payload,separators=(",",":"),sort_keys=True).encode("utf-8")

def _verify(secret:str,body:bytes,signature:str|None):
    if not signature:
        return False
    expected=hmac.new(secret.encode("utf-8"),body,hashlib.sha256).hexdigest()
    supplied=signature.removeprefix("sha256=")
    return hmac.compare_digest(expected,supplied)

async def receive(payload,signature:str|None,actor_id:str):
    pg = await current_pg()
    profile=await q.get(pg, observability_receiver_profiles, observability_receiver_profiles.c.key == payload.profile_key.upper(), observability_receiver_profiles.c.active == True)
    if profile is None:
        raise HTTPException(status_code=409,detail="Observability receiver profile is not active")
    env_name=profile["secret_env_var"]
    secret=os.getenv(env_name)
    if not secret:
        raise HTTPException(status_code=503,detail="Observability receiver signing secret is not configured")
    body=_canonical(payload.model_dump())
    now=datetime.now(UTC)
    if not _verify(secret,body,signature):
        await q.insert(pg, observability_signature_failures, {
            "profile_key":profile["key"],
            "service_key":payload.service_key.upper(),
            "created_at":now,
        })
        raise HTTPException(status_code=401,detail="Invalid observability webhook signature")
    record=payload.model_dump()
    if not payload.external_event_id:
        record.pop("external_event_id",None)
    result=await q.insert(pg, observability_receiver_events, {
        **record,
        "profile_key":profile["key"],
        "service_key":payload.service_key.upper(),
        "signature_verified":True,
        "created_by":actor_id,
        "created_at":now,
    })
    adapter_result=await ingest_adapter(
        ObservabilityEventIngest(
            source=profile.get("source","otel"),
            event_type=payload.event_type,
            external_event_id=payload.external_event_id,
            service_key=payload.service_key,
            severity=payload.severity,
            status=payload.status,
            title=payload.title,
            description=payload.description,
            attributes=payload.attributes,
        ),
        actor_id,
    )
    return {"receiver_event_id":str(result["_id"]),"signature_verified":True,"adapter":adapter_result}

async def summary():
    pg = await current_pg()
    profiles=await q.find(pg, observability_receiver_profiles, order_by=observability_receiver_profiles.c.key.asc(), limit=1000)
    events=await q.find(pg, observability_receiver_events, order_by=observability_receiver_events.c.created_at.desc(), limit=200)
    failures=await q.find(pg, observability_signature_failures, order_by=observability_signature_failures.c.created_at.desc(), limit=100)
    return {"profiles":[serialize(r) or {} for r in profiles],"events":[serialize(r) or {} for r in events],"signature_failures":[serialize(r) or {} for r in failures]}

