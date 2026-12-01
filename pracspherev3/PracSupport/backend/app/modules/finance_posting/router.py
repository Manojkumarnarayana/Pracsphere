
from fastapi import APIRouter, Depends

from app.modules.finance_posting.schema import (
    CreditNoteCreate,
    InvoicePostRequest,
    TaxJurisdictionRuleUpsert,
)
from app.modules.finance_posting.service import (
    create_credit_note,
    post_invoice,
    upsert_tax_rule,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/finance-posting",
    tags=["Finance Posting"],
)


@router.put("/tax-rules/{key}")
async def tax_rule(
    key: str,
    payload: TaxJurisdictionRuleUpsert,
    user: AuthUser = Depends(
        require_any_permission("billing.manage")
    ),
):
    payload.key = key.upper()

    return await upsert_tax_rule(
        payload,
        user.id,
    )


@router.post("/invoices/post")
async def post(
    payload: InvoicePostRequest,
    user: AuthUser = Depends(
        require_any_permission("billing.manage")
    ),
):
    return await post_invoice(
        payload,
        user.id,
    )


@router.post("/credit-notes", status_code=201)
async def credit_note(
    payload: CreditNoteCreate,
    user: AuthUser = Depends(
        require_any_permission("billing.manage")
    ),
):
    return await create_credit_note(
        payload,
        user.id,
    )