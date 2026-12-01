
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.knowledge_search_analytics.schema import (
    KnowledgeSearchEventCreate,
    KnowledgeSearchSnapshotRequest,
)
from app.modules.knowledge_search_analytics.service import (
    record_event,
    snapshot,
    summary,
)


router = APIRouter(
    prefix="/knowledge-search-analytics",
    tags=["Knowledge Search Analytics"],
)


@router.post("/events", status_code=201)
async def event(
    payload: KnowledgeSearchEventCreate,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await record_event(payload, user.id)


@router.post("/snapshots")
async def create_snapshot(
    payload: KnowledgeSearchSnapshotRequest,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await snapshot(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
