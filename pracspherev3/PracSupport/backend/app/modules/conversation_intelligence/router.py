
from fastapi import APIRouter, Depends

from app.modules.conversation_intelligence.schema import ConversationIntelligenceRunRequest
from app.modules.conversation_intelligence.service import run_intelligence
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/conversation-intelligence",
    tags=["Conversation Intelligence"],
)


@router.post("/runs")
async def run(
    payload: ConversationIntelligenceRunRequest,
    user: AuthUser = Depends(
        require_any_permission("voice.supervise")
    ),
):
    return await run_intelligence(
        payload,
        user.id,
    )