import os
from datetime import UTC,datetime
from app.db.base import is_object_id, object_id
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.governed_action_adapters import governed_action_adapter_profiles, governed_action_execution_requests, governed_resolution_plan_steps, governed_resolution_plans

async def upsert_profile(payload,actor_id:str):
    pg = await current_pg()
    key=payload.key.upper()
    now=datetime.now(UTC)
    await q.upsert(pg, governed_action_adapter_profiles, match=match_of({"key":key}), **update_args(governed_action_adapter_profiles, {"$set":{**payload.model_dump(),"key":key,"updated_by":actor_id,"updated_at":now},
         "$setOnInsert":{"created_by":actor_id,"created_at":now}}))
    return serialize(await q.get(pg, governed_action_adapter_profiles, *conds(governed_action_adapter_profiles, {"key":key}))) or {}

async def request_execution(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.plan_id) or not is_object_id(payload.step_id):
        raise HTTPException(status_code=404,detail="Resolution plan or step not found")
    plan=await q.get(pg, governed_resolution_plans, *conds(governed_resolution_plans, {"_id":object_id(payload.plan_id)}))
    step=await q.get(pg, governed_resolution_plan_steps, *conds(governed_resolution_plan_steps, {"_id":object_id(payload.step_id),"plan_id":payload.plan_id}))
    if plan is None or step is None:
        raise HTTPException(status_code=404,detail="Resolution plan or step not found")
    if plan.get("state")!="approved":
        raise HTTPException(status_code=409,detail="Resolution plan must be approved before action requests")
    profile=await q.get(pg, governed_action_adapter_profiles, *conds(governed_action_adapter_profiles, {"key":payload.adapter_key.upper(),"active":True}))
    if profile is None:
        raise HTTPException(status_code=409,detail="Governed action adapter is not active")
    if step.get("action_type") not in profile.get("allowed_action_types",[]):
        raise HTTPException(status_code=409,detail="Action type is not permitted by adapter policy")
    now=datetime.now(UTC)
    result=await q.insert(pg, governed_action_execution_requests, {
        **payload.model_dump(),
        "adapter_key":profile["key"],
        "action_type":step.get("action_type"),
        "state":"queued",
        "approval_evidence":{"plan_state":"approved","approval_id":plan.get("approval_id")},
        "requested_by":actor_id,
        "created_at":now,
        "updated_at":now,
    })
    return {"request_id":str(result["_id"]),"state":"queued","execution_enabled":os.getenv("PRACSUPPORT_GOVERNED_ACTION_EXECUTION_ENABLED","false").lower()=="true"}

async def recent():
    pg = await current_pg()
    profiles=await q.find(pg, governed_action_adapter_profiles, order_by=order(governed_action_adapter_profiles, [("key", 1)]), limit=1000)
    requests=await q.find(pg, governed_action_execution_requests, order_by=order(governed_action_execution_requests, [("created_at", -1)]), limit=200)
    return {"profiles":[serialize(r) or {} for r in profiles],"requests":[serialize(r) or {} for r in requests]}
