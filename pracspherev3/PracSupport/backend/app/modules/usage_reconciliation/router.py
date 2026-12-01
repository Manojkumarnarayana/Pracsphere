
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.usage_reconciliation.schema import (
    TaxProfileUpsert,
    UsageReconciliationRunRequest,
)
from app.modules.usage_reconciliation.service import (
    reconcile,
    upsert_tax_profile,
)


router = APIRouter(
    prefix="/usage-reconciliation",
    tags=["Usage Reconciliation"],
)


@router.put("/tax-profiles/{key}")
async def tax_profile(
    key: str,
    payload: TaxProfileUpsert,
    user: AuthUser = Depends(
        require_any_permission(
            "billing.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_tax_profile(
        payload,
        user.id,
    )


@router.post("/runs")
async def run(
    payload: UsageReconciliationRunRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "billing.manage"
        )
    ),
):
    return await reconcile(
        payload,
        user.id,
    )