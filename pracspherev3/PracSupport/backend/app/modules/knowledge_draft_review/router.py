from fastapi import APIRouter, Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.knowledge_draft_review.schema import KnowledgeDuplicateScanRequest, KnowledgeReviewerAssignmentCreate
from app.modules.knowledge_draft_review.service import assign, scan, summary

router = APIRouter(prefix="/knowledge-draft-review", tags=["Knowledge Draft Review"])


@router.post("/duplicate-scan")
async def duplicate_scan(payload: KnowledgeDuplicateScanRequest, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await scan(payload, user.id)


@router.post("/reviewer-assignments")
async def reviewer(payload: KnowledgeReviewerAssignmentCreate, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await assign(payload, user.id)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await summary()
