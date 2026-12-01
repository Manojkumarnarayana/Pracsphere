
from fastapi import APIRouter, Depends

from app.modules.esignature.schema import (
    EnvelopeCreate,
    EnvelopeStatusUpdate,
    EsignProviderUpsert,
)
from app.modules.esignature.service import (
    create_envelope,
    update_status,
    upsert_provider,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/esignature",
    tags=["E-Signature"],
)


@router.put("/providers/{key}")
async def provider(
    key: str,
    payload: EsignProviderUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "esignature.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_provider(
        payload,
        user.id,
    )


@router.post("/envelopes", status_code=201)
async def envelope(
    payload: EnvelopeCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "esignature.send"
        )
    ),
):
    return await create_envelope(
        payload,
        user.id,
    )


@router.post("/envelopes/{envelope_id}/status")
async def envelope_status(
    envelope_id: str,
    payload: EnvelopeStatusUpdate,
    user: AuthUser = Depends(
        require_any_permission(
            "esignature.manage"
        )
    ),
):
    return await update_status(
        envelope_id,
        payload,
        user.id,
    )