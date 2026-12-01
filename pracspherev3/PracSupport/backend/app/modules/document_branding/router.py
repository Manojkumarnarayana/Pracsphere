
from fastapi import APIRouter, Depends

from app.modules.document_branding.render_schema import BrandedCommercialRenderRequest
from app.modules.document_branding.render_service import render_branded
from app.modules.document_branding.schema import DocumentBrandProfileUpsert
from app.modules.document_branding.service import upsert_profile
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/document-branding",
    tags=["Document Branding"],
)


@router.put("/profiles/{key}")
async def profile(
    key: str,
    payload: DocumentBrandProfileUpsert,
    user: AuthUser = Depends(
        require_any_permission("contract.generate")
    ),
):
    payload.key = key.upper()

    return await upsert_profile(
        payload,
        user.id,
    )


@router.post("/render")
async def render_document(
    payload: BrandedCommercialRenderRequest,
    user: AuthUser = Depends(
        require_any_permission("contract.generate")
    ),
):
    return await render_branded(
        payload,
        user.id,
    )