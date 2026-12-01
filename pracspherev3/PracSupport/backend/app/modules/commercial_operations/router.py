
from fastapi import APIRouter, Depends

from app.modules.commercial_operations.schema import (
    ReconciliationCreate,
    RenewalApprovalDecision,
    RenewalQuoteCreate,
    TaxRuleCreate,
)
from app.modules.commercial_operations.service import (
    compute_ageing,
    create_invoice_lines,
    create_quote,
    create_renewal_approval,
    create_tax_rule,
    decide_renewal,
    reconcile_payment,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/commercial-operations",
    tags=["Commercial Operations"],
)


@router.post(
    "/renewals/{renewal_task_id}/approval",
    status_code=201,
)
async def renewal_approval(
    renewal_task_id: str,
    user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.manage"
        )
    ),
):
    return await create_renewal_approval(
        renewal_task_id,
        user.id,
    )


@router.post("/renewal-approvals/{approval_id}/decision")
async def renewal_decision(
    approval_id: str,
    payload: RenewalApprovalDecision,
    user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.approve"
        )
    ),
):
    return await decide_renewal(
        approval_id,
        payload,
        user.id,
    )


@router.post(
    "/renewal-quotes",
    status_code=201,
)
async def renewal_quote(
    payload: RenewalQuoteCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.manage"
        )
    ),
):
    return await create_quote(
        payload,
        user.id,
    )


@router.post(
    "/tax-rules",
    status_code=201,
)
async def tax_rule(
    payload: TaxRuleCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.manage"
        )
    ),
):
    return await create_tax_rule(
        payload,
        user.id,
    )


@router.post("/invoices/{invoice_number}/lines")
async def invoice_lines(
    invoice_number: str,
    payload: dict,
    _user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.manage"
        )
    ),
):
    return await create_invoice_lines(
        invoice_number,
        list(
            payload.get(
                "lines",
                [],
            )
        ),
    )


@router.post(
    "/payment-reconciliations",
    status_code=201,
)
async def reconcile(
    payload: ReconciliationCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.manage"
        )
    ),
):
    return await reconcile_payment(
        payload,
        user.id,
    )


@router.get("/ageing")
async def ageing(
    _user: AuthUser = Depends(
        require_any_permission(
            "commercial_ops.read"
        )
    ),
):
    return await compute_ageing()