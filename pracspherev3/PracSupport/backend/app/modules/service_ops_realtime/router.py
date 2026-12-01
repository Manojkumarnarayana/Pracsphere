from fastapi import (
    APIRouter,
    Depends,
    Query,
    WebSocket,
    WebSocketDisconnect,
)

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.service_ops_realtime.service import (
    mint_token,
    verify_token,
    websocket_loop,
)


router = APIRouter(
    prefix="/service-ops-realtime",
    tags=["Service Operations Realtime"],
)


@router.post("/token")
async def token(
    user: AuthUser = Depends(
        require_any_permission("support.manage")
    ),
):
    return mint_token(
        user.id
    )


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
):
    payload = verify_token(
        token
    )

    if payload is None:
        await websocket.close(
            code=4401
        )
        return

    await websocket.accept()

    try:
        await websocket_loop(
            websocket,
            payload,
        )

    except WebSocketDisconnect:
        return
