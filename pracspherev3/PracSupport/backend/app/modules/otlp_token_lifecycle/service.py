import hashlib,secrets
from datetime import UTC,datetime
from app.db.base import is_object_id, object_id
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.otlp_policy_dashboard import otlp_source_quota_events, otlp_source_quotas, otlp_source_token_lifecycle_events, otlp_source_tokens

def _hash(value:str):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

async def rotate(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.token_id):
        raise HTTPException(status_code=404,detail="OTLP source token not found")
    row=await q.get(pg, otlp_source_tokens, *conds(otlp_source_tokens, {"_id":object_id(payload.token_id)}))
    if row is None:
        raise HTTPException(status_code=404,detail="OTLP source token not found")
    token=secrets.token_urlsafe(32); now=datetime.now(UTC)
    await q.update_one(pg, otlp_source_tokens, *conds(otlp_source_tokens, {"_id":row["_id"]}), **update_args(otlp_source_tokens, {"$set":{
        "token_hash":_hash(token),"token_prefix":token[:8],"rotated_at":now,"rotated_by":actor_id,"updated_at":now,"active":True
    }}))
    await q.insert(pg, otlp_source_token_lifecycle_events, {
        "token_id":payload.token_id,"event_type":"rotated","actor_id":actor_id,"created_at":now
    })
    return {"token_id":payload.token_id,"token":token,"token_prefix":token[:8],"shown_once":True}

async def revoke(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.token_id):
        raise HTTPException(status_code=404,detail="OTLP source token not found")
    row=await q.get(pg, otlp_source_tokens, *conds(otlp_source_tokens, {"_id":object_id(payload.token_id)}))
    if row is None:
        raise HTTPException(status_code=404,detail="OTLP source token not found")
    now=datetime.now(UTC)
    await q.update_one(pg, otlp_source_tokens, *conds(otlp_source_tokens, {"_id":row["_id"]}), **update_args(otlp_source_tokens, {"$set":{
        "active":False,"revoked_at":now,"revoked_by":actor_id,"revoke_reason":payload.reason,"updated_at":now
    }}))
    await q.insert(pg, otlp_source_token_lifecycle_events, {
        "token_id":payload.token_id,"event_type":"revoked","reason":payload.reason,"actor_id":actor_id,"created_at":now
    })
    return {"token_id":payload.token_id,"state":"revoked"}

async def upsert_quota(payload,actor_id:str):
    pg = await current_pg()
    now=datetime.now(UTC); profile=payload.profile_key.upper(); source=payload.source_key.upper()
    await q.upsert(pg, otlp_source_quotas, match=match_of({"profile_key":profile,"source_key":source}), **update_args(otlp_source_quotas, {"$set":{
        **payload.model_dump(),"profile_key":profile,"source_key":source,"updated_by":actor_id,"updated_at":now
    },"$setOnInsert":{"created_by":actor_id,"created_at":now}}))
    return serialize(await q.get(pg, otlp_source_quotas, *conds(otlp_source_quotas, {"profile_key":profile,"source_key":source}))) or {}

async def enforce_quota(profile_key:str,source_key:str):
    pg = await current_pg()
    quota=await q.get(pg, otlp_source_quotas, *conds(otlp_source_quotas, {"profile_key":profile_key.upper(),"source_key":source_key.upper(),"active":True}))
    if quota is None:
        return {"quota_enforced":False}
    now=datetime.now(UTC); day=now.date().isoformat()
    event=await q.upsert(await current_pg(), otlp_source_quota_events, match={"profile_key":profile_key.upper(),"source_key":source_key.upper(),"day":day},
                         inc={"count":1}, set_on_insert={"created_at":now})
    count=int(event.get("count",0)); limit=int(quota["daily_event_quota"])
    if count>limit:
        raise HTTPException(status_code=429,detail="OTLP source daily quota exceeded")
    return {"quota_enforced":True,"count":count,"limit":limit}

async def summary():
    pg = await current_pg()
    lifecycle=await q.find(pg, otlp_source_token_lifecycle_events, *conds(otlp_source_token_lifecycle_events, {}), order_by=order(otlp_source_token_lifecycle_events, [("created_at", -1)]), limit=200)
    quotas=await q.find(pg, otlp_source_quotas, *conds(otlp_source_quotas, {}), order_by=order(otlp_source_quotas, [("updated_at", -1)]), limit=200)
    events=await q.find(pg, otlp_source_quota_events, *conds(otlp_source_quota_events, {}), order_by=order(otlp_source_quota_events, [("day", -1)]), limit=200)
    return {"lifecycle_events":[serialize(r) or {} for r in lifecycle],"quotas":[serialize(r) or {} for r in quotas],"quota_events":[serialize(r) or {} for r in events]}
