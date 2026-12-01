from fastapi import APIRouter, HTTPException, Query, Request

from .logic import evaluate
from .schema import EvaluationRequest, ResourceCreate, ResourceDecision
from .service import get_record, history, list_records, record_decision, state_summary, upsert_record

router = APIRouter(prefix="/delivery/command-center/executive-delivery-digest", tags=["Revised Batch 71 - Executive Delivery Digest"])


@router.get("")
async def list_items(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    state: str | None = None,
    project_key: str | None = None,
    program_key: str | None = None,
    portfolio_key: str | None = None,
    client_key: str | None = None,
    rag_status: str | None = None,
):
    return await list_records(
        limit=limit,
        state=state,
        project_key=project_key,
        program_key=program_key,
        portfolio_key=portfolio_key,
        client_key=client_key,
        rag_status=rag_status,
    )


@router.get("/summary")
async def summary(request: Request):
    return await state_summary()


@router.post("/evaluate")
async def evaluate_item(payload: EvaluationRequest):
    return evaluate(**payload.model_dump())


@router.get("/{key}")
async def get_item(key: str, request: Request):
    row = await get_record(key)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Unknown Batch 71 resource: {key}")
    return row


@router.post("")
async def save_item(payload: ResourceCreate, request: Request):
    return await upsert_record(payload.model_dump())


@router.post("/{key}/decision")
async def decide(key: str, payload: ResourceDecision, request: Request):
    try:
        return await record_decision(key=key, decision=payload.decision, reason=payload.reason)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown Batch 71 resource: {key}")


@router.get("/{key}/history")
async def get_history(key: str, request: Request, limit: int = Query(default=100, ge=1, le=500)):
    return await history(key, limit=limit)
