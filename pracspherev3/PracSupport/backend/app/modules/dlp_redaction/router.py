
from fastapi import APIRouter, Depends

from app.modules.dlp_redaction.schema import (
    RedactionPolicyUpsert,
    RedactTextRequest,
)
from app.modules.dlp_redaction.service import (
    redact,
    upsert_policy,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/dlp-redaction",
    tags=["DLP Redaction"],
)


@router.put("/policies/{key}")
async def policy(
    key: str,
    payload: RedactionPolicyUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "content_security.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_policy(
        payload,
        user.id,
    )


@router.post("/redact")
async def redact_endpoint(
    payload: RedactTextRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "content_security.scan"
        )
    ),
):
    return await redact(
        payload,
        user.id,
    )