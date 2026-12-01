from datetime import UTC,datetime
from app.db.base import is_object_id, object_id
from fastapi import HTTPException
from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import order, conds
from app.db.tables.customer_success_portfolio import customer_executive_scorecards, customer_outcome_attributions, customer_success_portfolio_snapshots
from app.db.tables.case_intelligence import support_cases
from app.db.tables.customer_incident_comms import major_customer_incidents
from app.db.tables.customer_outcomes import customer_health_fusion_snapshots, customer_outcome_scores, customer_risk_signals, customer_success_action_plans, ebr_presentation_packs

async def _customer_card(customer_key:str):
    pg = await current_pg()
    key=customer_key.upper()
    health=await q.get(pg, customer_health_fusion_snapshots, *conds(customer_health_fusion_snapshots, {"customer_key":key}), order_by=order(customer_health_fusion_snapshots, [("created_at",-1)]))
    outcome=await q.get(pg, customer_outcome_scores, *conds(customer_outcome_scores, {"customer_key":key}), order_by=order(customer_outcome_scores, [("created_at",-1)]))
    risk=await q.get(pg, customer_risk_signals, *conds(customer_risk_signals, {"customer_key":key}), order_by=order(customer_risk_signals, [("created_at",-1)]))
    open_cases=await q.count(pg, support_cases, *conds(support_cases, {"customer_key":key,"state":{"$nin":["resolved","closed"]}}))
    active_major=await q.count(pg, major_customer_incidents, *conds(major_customer_incidents, {"customer_key":key,"status":{"$nin":["resolved","closed"]}}))
    plans=await q.count(pg, customer_success_action_plans, *conds(customer_success_action_plans, {"customer_key":key,"state":"active"}))
    return {
        "customer_key":key,
        "health_score":health.get("health_score") if health else None,
        "outcome_score":outcome.get("overall_score") if outcome else None,
        "churn_score":risk.get("churn_score") if risk else None,
        "expansion_score":risk.get("expansion_score") if risk else None,
        "open_cases":open_cases,
        "active_major_incidents":active_major,
        "active_success_plans":plans,
    }

async def create_portfolio_snapshot(payload,actor_id:str):
    pg = await current_pg()
    keys=[value.upper() for value in payload.customer_keys]
    if not keys:
        rows=await q.find(pg, support_cases, *conds(support_cases, {
                "customer_key": {"$ne": None},
            }), limit=10000)

        keys=sorted(
            {
                str(row["customer_key"]).upper()
                for row in rows
                if row.get("customer_key")
            }
        )
    cards=[]
    for key in keys[:1000]:
        cards.append(await _customer_card(key))
    now=datetime.now(UTC)
    avg_health=sum(float(c["health_score"]) for c in cards if c["health_score"] is not None)
    health_count=sum(1 for c in cards if c["health_score"] is not None)
    result=await q.insert(pg, customer_success_portfolio_snapshots, {
        "customer_count":len(cards),
        "average_health_score":round(avg_health/health_count,2) if health_count else None,
        "customers":cards,
        "created_by":actor_id,
        "created_at":now,
    })
    return {"snapshot_id":str(result["_id"]),"customers":cards}

async def create_scorecard(payload,actor_id:str):
    pg = await current_pg()
    card=await _customer_card(payload.customer_key)
    key=payload.customer_key.upper()
    ebr=await q.get(pg, ebr_presentation_packs, *conds(ebr_presentation_packs, {"customer_key":key}), order_by=order(ebr_presentation_packs, [("created_at",-1)]))
    now=datetime.now(UTC)
    result=await q.insert(pg, customer_executive_scorecards, {
        "customer_key":key,
        "period_label":payload.period_label,
        "portfolio_card":card,
        "latest_ebr_pack_id":str(ebr["_id"]) if ebr else None,
        "state":"generated",
        "created_by":actor_id,
        "created_at":now,
    })
    return {"scorecard_id":str(result["_id"]),"customer_key":key,"scorecard":card}

async def attribute_outcome(payload,actor_id:str):
    pg = await current_pg()
    key=payload.customer_key.upper()
    outcome=None
    if payload.outcome_score_id:
        if not is_object_id(payload.outcome_score_id):
            raise HTTPException(status_code=404,detail="Customer outcome score not found")
        outcome=await q.get(pg, customer_outcome_scores, *conds(customer_outcome_scores, {"_id":object_id(payload.outcome_score_id),"customer_key":key}))
    else:
        outcome=await q.get(pg, customer_outcome_scores, *conds(customer_outcome_scores, {"customer_key":key}), order_by=order(customer_outcome_scores, [("created_at",-1)]))
    if outcome is None:
        raise HTTPException(status_code=404,detail="Customer outcome score not found")
    health=await q.get(pg, customer_health_fusion_snapshots, *conds(customer_health_fusion_snapshots, {"customer_key":key}), order_by=order(customer_health_fusion_snapshots, [("created_at",-1)]))
    risk=await q.get(pg, customer_risk_signals, *conds(customer_risk_signals, {"customer_key":key}), order_by=order(customer_risk_signals, [("created_at",-1)]))
    outcome_score=float(outcome.get("overall_score",0))
    health_score=float(health.get("health_score",50)) if health else 50.0
    signal=(
        float(risk.get("expansion_score",50))
        if payload.attribution_type=="expansion" and risk
        else 100.0-float(risk.get("churn_score",50))
        if risk
        else 50.0
    )
    confidence=max(0.0,min(100.0,outcome_score*0.45+health_score*0.30+signal*0.25))
    now=datetime.now(UTC)
    result=await q.insert(pg, customer_outcome_attributions, {
        "customer_key":key,
        "outcome_score_id":str(outcome["_id"]),
        "attribution_type":payload.attribution_type,
        "target_reference":payload.target_reference,
        "confidence_score":round(confidence,2),
        "state":"review_required",
        "created_by":actor_id,
        "created_at":now,
    })
    return {"attribution_id":str(result["_id"]),"confidence_score":round(confidence,2),"state":"review_required"}

async def summary():
    pg = await current_pg()
    portfolios=await q.find(pg, customer_success_portfolio_snapshots, order_by=order(customer_success_portfolio_snapshots, [("created_at", -1)]), limit=20)
    scorecards=await q.find(pg, customer_executive_scorecards, order_by=order(customer_executive_scorecards, [("created_at", -1)]), limit=100)
    attributions=await q.find(pg, customer_outcome_attributions, order_by=order(customer_outcome_attributions, [("created_at", -1)]), limit=100)
    return {"portfolios":[serialize(r) or {} for r in portfolios],"scorecards":[serialize(r) or {} for r in scorecards],"attributions":[serialize(r) or {} for r in attributions]}
