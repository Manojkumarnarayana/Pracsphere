
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.voice_offer_runtime.router import supervisor_token
from app.modules.voice_supervisor_runtime.schema import AdapterRunRequest
from app.modules.voice_supervisor_runtime.service import (
    run_adapters,
    wallboard,
)


router = APIRouter(
    prefix="/voice-supervisor-runtime",
    tags=["Voice Supervisor Runtime"],
)


@router.post("/token/refresh")
async def token_refresh(
    user: AuthUser = Depends(
        require_any_permission("voice.supervise")
    ),
):
    return await supervisor_token(
        user
    )


@router.post("/adapters/run")
async def adapter_run(
    payload: AdapterRunRequest,
    _user: AuthUser = Depends(
        require_any_permission("voice_gateway.manage")
    ),
):
    return await run_adapters(
        payload.source.lower(),
        payload.limit,
    )


@router.get("/wallboard")
async def live_wallboard(
    _user: AuthUser = Depends(
        require_any_permission("voice.supervise")
    ),
):
    return await wallboard()