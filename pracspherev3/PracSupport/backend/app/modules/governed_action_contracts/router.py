
from fastapi import APIRouter, Depends

from app.modules.governed_action_contracts.schema import (
    GovernedActionContractUpsert,
    GovernedActionDryRunRequest,
    GovernedActionRollbackRequest,
)
from app.modules.governed_action_contracts.service import (
    dry_run,
    request_rollback,
    summary,
    upsert_contract,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/governed-action-contracts",
    tags=["Governed Action Contracts"],
)


@router.post("/contracts")
async def contract(
    payload: GovernedActionContractUpsert,
    user: AuthUser = Depends(require_any_permission("platform.manage")),
):
    return await upsert_contract(payload, user.id)


@router.post("/dry-runs")
async def run_dry_run(
    payload: GovernedActionDryRunRequest,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await dry_run(payload, user.id)


@router.post("/rollback-requests")
async def rollback(
    payload: GovernedActionRollbackRequest,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await request_rollback(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
