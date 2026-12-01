
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.voice_queue_runtime.schema import (
    VoiceQueueEnqueue,
    VoiceQueueUpsert,
)
from app.modules.voice_queue_runtime.service import (
    enqueue,
    snapshot_supervisor,
    upsert_queue,
)


router = APIRouter(
    prefix="/voice-queue-runtime",
    tags=["Voice Queue Runtime"],
)


@router.put("/queues/{key}")
async def queue(
    key: str,
    payload: VoiceQueueUpsert,
    user: AuthUser = Depends(
        require_any_permission("voice_gateway.manage")
    ),
):
    payload.key = key.upper()

    return await upsert_queue(
        payload,
        user.id,
    )


@router.post("/enqueue", status_code=201)
async def queue_call(
    payload: VoiceQueueEnqueue,
    user: AuthUser = Depends(
        require_any_permission("voice.use")
    ),
):
    return await enqueue(
        payload,
        user.id,
    )


@router.get("/supervisor")
async def supervisor(
    _user: AuthUser = Depends(
        require_any_permission("voice.supervise")
    ),
):
    return await snapshot_supervisor()