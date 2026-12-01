from datetime import UTC,datetime
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, match_of, order, update_args
from app.db.tables.routing_policy_guardrails import (
    routing_policy_guardrail_profiles,
    routing_policy_recommendation_history,
    routing_policy_rollback_requests,
)
from app.db.tables.routing_experiment_governance import routing_experiment_results, routing_simulation_policies

async def upsert_profile(payload,actor_id:str):
    pg = await current_pg()
    key=payload.key.upper(); now=datetime.now(UTC)
    await q.upsert(pg, routing_policy_guardrail_profiles, match=match_of({"key":key}), **update_args(routing_policy_guardrail_profiles, {"$set":{
        **payload.model_dump(),"key":key,"updated_by":actor_id,"updated_at":now
    },"$setOnInsert":{"created_by":actor_id,"created_at":now}}))
    return serialize(await q.get(pg, routing_policy_guardrail_profiles, *conds(routing_policy_guardrail_profiles, {"key":key}))) or {}

async def record_recommendation(policy_key:str,actor_id:str):
    pg = await current_pg()
    now=datetime.now(UTC)
    previous=await q.get(pg, routing_simulation_policies, routing_simulation_policies.c.recommended == True, routing_simulation_policies.c.key.is_distinct_from(policy_key.upper()))
    await q.insert(pg, routing_policy_recommendation_history, {
        "policy_key":policy_key.upper(),
        "previous_policy_key":previous.get("key") if previous else None,
        "created_by":actor_id,
        "created_at":now,
    })

async def evaluate_guardrails(policy_key:str):
    pg = await current_pg()
    profile=await q.get(pg, routing_policy_guardrail_profiles, *conds(routing_policy_guardrail_profiles, {"active":True}), order_by=order(routing_policy_guardrail_profiles, [("updated_at",-1)]))
    if profile is None:
        return {"passed":True,"reasons":[]}
    results=await q.find(pg, routing_experiment_results, routing_experiment_results.c.policy_key == policy_key.upper(), order_by=routing_experiment_results.c.created_at.desc().nulls_last(), limit=500)
    if not results:
        return {"passed":True,"reasons":[]}
    breaches=sum(1 for r in results if r.get("sla_breached"))
    breach_rate=breaches/len(results)*100
    csat=[float(r["customer_satisfaction"]) for r in results if r.get("customer_satisfaction") is not None]
    resolution=[float(r["resolution_minutes"]) for r in results if r.get("resolution_minutes") is not None]
    reasons=[]
    if breach_rate>float(profile["maximum_sla_breach_rate_percent"]):
        reasons.append("sla_breach_rate")
    if csat and sum(csat)/len(csat)<float(profile["minimum_csat"]):
        reasons.append("csat")
    if resolution and sum(resolution)/len(resolution)>float(profile["maximum_resolution_minutes"]):
        reasons.append("resolution_time")
    return {"passed":not reasons,"reasons":reasons}

async def request_rollback(payload,actor_id:str):
    pg = await current_pg()
    current=payload.current_policy_key.upper()
    history=await q.get(pg, routing_policy_recommendation_history, *conds(routing_policy_recommendation_history, {"policy_key":current}), order_by=order(routing_policy_recommendation_history, [("created_at",-1)]))
    if history is None or not history.get("previous_policy_key"):
        raise HTTPException(status_code=409,detail="No prior recommended routing policy is available")
    guardrail=await evaluate_guardrails(current)
    now=datetime.now(UTC)
    result=await q.insert(pg, routing_policy_rollback_requests, {
        "current_policy_key":current,
        "previous_policy_key":history["previous_policy_key"],
        "reason":payload.reason,
        "guardrail_result":guardrail,
        "state":"approval_required",
        "requested_by":actor_id,
        "created_at":now,
    })
    return {"rollback_request_id":str(result["_id"]),"previous_policy_key":history["previous_policy_key"],"state":"approval_required","automatic_rollback":False}

async def summary():
    pg = await current_pg()
    profiles=await q.find(pg, routing_policy_guardrail_profiles, *conds(routing_policy_guardrail_profiles, {}), limit=1000)
    history=await q.find(pg, routing_policy_recommendation_history, *conds(routing_policy_recommendation_history, {}), order_by=order(routing_policy_recommendation_history, [("created_at", -1)]), limit=100)
    rollbacks=await q.find(pg, routing_policy_rollback_requests, *conds(routing_policy_rollback_requests, {}), order_by=order(routing_policy_rollback_requests, [("created_at", -1)]), limit=100)
    return {"profiles":[serialize(r) or {} for r in profiles],"history":[serialize(r) or {} for r in history],"rollbacks":[serialize(r) or {} for r in rollbacks]}
