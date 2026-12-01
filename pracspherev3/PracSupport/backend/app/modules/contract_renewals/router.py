
from fastapi import APIRouter, Depends

from app.modules.devops.service import serialize
from app.modules.contract_renewals.schema import RenewalRuleCreate
from app.modules.contract_renewals.service import (
    create_rule,
    run_renewal_scan,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.contract_renewals import contract_renewal_tasks


router = APIRouter(
    prefix="/contract-renewals",
    tags=["Contract Renewals"],
)


@router.post(
    "/rules",
    status_code=201,
)
async def rule(
    payload: RenewalRuleCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "contracts.manage"
        )
    ),
):
    return await create_rule(
        payload,
        user.id,
    )


@router.post("/scan")
async def scan(
    _user: AuthUser = Depends(
        require_any_permission(
            "contracts.manage"
        )
    ),
):
    return await run_renewal_scan()


@router.get("/tasks")
async def tasks(
    _user: AuthUser = Depends(
        require_any_permission(
            "commercial.read"
        )
    ),
):
    pg = await current_pg()
    items = await q.find(pg, contract_renewal_tasks, order_by=contract_renewal_tasks.c.end_date.asc(), limit=10000)

    return {
        "items": [
            serialize(
                item
            ) or {}
            for item in items
        ],
        "total":
            len(items),
    }