from datetime import UTC,datetime
from app.db.base import is_object_id, object_id
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, match_of, update_args
from app.db.tables.customer_incident_portal import customer_incident_portal_entries, customer_incident_portal_timelines
from app.db.tables.customer_incident_comms import major_customer_incidents

async def create_timeline(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.major_incident_id):
        raise HTTPException(status_code=404,detail="Major customer incident not found")
    major=await q.get(pg, major_customer_incidents, *conds(major_customer_incidents, {"_id":object_id(payload.major_incident_id)}))
    if major is None:
        raise HTTPException(status_code=404,detail="Major customer incident not found")
    now=datetime.now(UTC)
    customer_key=payload.customer_key.upper()
    await q.upsert(pg, customer_incident_portal_timelines, match=match_of({"major_incident_id":payload.major_incident_id,"customer_key":customer_key}), **update_args(customer_incident_portal_timelines, {"$set":{"major_incident_id":payload.major_incident_id,"customer_key":customer_key,"state":"active","updated_by":actor_id,"updated_at":now},
         "$setOnInsert":{"created_by":actor_id,"created_at":now}}))
    row=await q.get(pg, customer_incident_portal_timelines, *conds(customer_incident_portal_timelines, {"major_incident_id":payload.major_incident_id,"customer_key":customer_key}))
    return serialize(row) or {}

async def add_entry(payload,actor_id:str):
    pg = await current_pg()
    if not is_object_id(payload.timeline_id):
        raise HTTPException(status_code=404,detail="Customer incident timeline not found")
    timeline=await q.get(pg, customer_incident_portal_timelines, *conds(customer_incident_portal_timelines, {"_id":object_id(payload.timeline_id)}))
    if timeline is None:
        raise HTTPException(status_code=404,detail="Customer incident timeline not found")
    now=datetime.now(UTC)
    result=await q.insert(pg, customer_incident_portal_entries, {
        **payload.model_dump(),
        "created_by":actor_id,
        "created_at":now,
    })
    return {"entry_id":str(result["_id"])}

async def get_timeline(timeline_id:str):
    pg = await current_pg()
    if not is_object_id(timeline_id):
        raise HTTPException(status_code=404,detail="Customer incident timeline not found")
    timeline=await q.get(pg, customer_incident_portal_timelines, *conds(customer_incident_portal_timelines, {"_id":object_id(timeline_id)}))
    if timeline is None:
        raise HTTPException(status_code=404,detail="Customer incident timeline not found")
    entries=await q.find(pg, customer_incident_portal_entries, *conds(customer_incident_portal_entries, {"timeline_id":timeline_id,"visibility":"customer"}), order_by=order(customer_incident_portal_entries, [("created_at", 1)]), limit=10000)
    return {"timeline":serialize(timeline) or {},"entries":[serialize(row) or {} for row in entries]}
