from app.modules.operations.record_crud import install_record_crud
from fastapi import APIRouter, HTTPException, Query, Request

from .schema import ResourceCreate, ResourceDecision
from .service import list_records, record_decision, upsert_record

router = APIRouter(
    prefix="/problem-investigation-timelines",
    tags=["Revised Batch 58"],
)


@router.get("")
async def list_items(
    request: Request,
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),
):
    return await list_records(
        limit,
    )


@router.post("")
async def save_item(
    payload: ResourceCreate,
    request: Request,
):
    return await upsert_record(
        payload.model_dump(),
    )


@router.post("/{key}/decision")
async def decide(
    key: str,
    payload: ResourceDecision,
    request: Request,
):
    try:
        return await record_decision(
            key=key,
            decision=payload.decision,
            reason=payload.reason,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown Batch 58 resource: {key}",
        ) from exc


install_record_crud(router, ResourceCreate, 'problem_investigation_timeline_profiles', 'problem_investigation_timeline_events')
