
from fastapi import APIRouter, Depends

from app.modules.commercial_rendering.schema import CommercialRenderRequest
from app.modules.commercial_rendering.service import render
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/commercial-rendering",
    tags=["Commercial Rendering"],
)


@router.post("/render")
async def render_document(
    payload: CommercialRenderRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "contract.generate"
        )
    ),
):
    return await render(
        payload,
        user.id,
    )