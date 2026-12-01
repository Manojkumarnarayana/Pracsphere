
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import (
    get_current_user,
    require_any_permission,
)
from app.modules.identity.schema import AuthUser
from app.modules.voice_platform.schema import (
    CallEvent,
    CallStart,
    IvrFlowUpsert,
    SipTrunkUpsert,
    VoiceQueueUpsert,
)
from app.modules.voice_platform.service import (
    add_call_event,
    register_agent_device,
    start_call,
    upsert_ivr,
    upsert_queue,
    upsert_trunk,
)


router = APIRouter(
    prefix="/voice",
    tags=["Voice Platform"],
)


@router.put("/trunks/{key}")
async def trunk(
    key: str,
    payload: SipTrunkUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_trunk(
        payload,
        user.id,
    )


@router.put("/queues/{key}")
async def queue(
    key: str,
    payload: VoiceQueueUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_queue(
        payload,
        user.id,
    )


@router.put("/ivr/{key}")
async def ivr(
    key: str,
    payload: IvrFlowUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_ivr(
        payload,
        user.id,
    )


@router.post(
    "/calls",
    status_code=201,
)
async def call(
    payload: CallStart,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.use"
        )
    ),
):
    return await start_call(
        payload,
        user.id,
    )


@router.post("/calls/{call_id}/events")
async def call_event(
    call_id: str,
    payload: CallEvent,
    user: AuthUser = Depends(
        require_any_permission(
            "voice.use"
        )
    ),
):
    return await add_call_event(
        call_id,
        payload,
        user.id,
    )


@router.put("/devices/{device_key}")
async def device(
    device_key: str,
    payload: dict,
    user: AuthUser = Depends(
        get_current_user
    ),
):
    return await register_agent_device(
        user_id=
            user.id,
        device_key=
            device_key,
        extension=
            payload.get(
                "extension"
            ),
    )