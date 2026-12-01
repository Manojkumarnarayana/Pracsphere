from fastapi import APIRouter, Depends, Request
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.public_status_runtime.schema import PublicStatusPageUpsert
from app.modules.public_status_runtime.service import public_page, summary, upsert_page

router = APIRouter(prefix="/public-status-runtime", tags=["Public Status Runtime"])


@router.post("/pages")
async def page(payload: PublicStatusPageUpsert, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await upsert_page(payload, user.id)


@router.get("/public/{slug}")
async def public(slug: str, request: Request):
    forwarded = request.headers.get("x-forwarded-for")
    client_key = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return await public_page(slug, client_key)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await summary()
