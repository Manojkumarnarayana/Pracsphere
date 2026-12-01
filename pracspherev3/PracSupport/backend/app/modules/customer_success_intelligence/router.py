
from fastapi import APIRouter, Depends

from app.modules.customer_success_intelligence.schema import (
    CustomerHealthFusionProfileUpsert,
    CustomerHealthFusionRequest,
    EbrMetricCaptureRequest,
    EbrMetricPackUpsert,
    SuccessPlaybookSuggestionRequest,
    SuccessPlaybookUpsert,
)
from app.modules.customer_success_intelligence.service import (
    capture_metric_pack,
    fuse_health,
    suggest_playbooks,
    summary,
    upsert_health_profile,
    upsert_metric_pack,
    upsert_playbook,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/customer-success-intelligence",
    tags=["Customer Success Intelligence"],
)


@router.post("/ebr-metric-packs")
async def metric_pack(
    payload: EbrMetricPackUpsert,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await upsert_metric_pack(payload, user.id)


@router.post("/ebr-metric-snapshots", status_code=201)
async def metric_snapshot(
    payload: EbrMetricCaptureRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await capture_metric_pack(payload, user.id)


@router.post("/playbooks")
async def playbook(
    payload: SuccessPlaybookUpsert,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await upsert_playbook(payload, user.id)


@router.post("/health-profiles")
async def health_profile(
    payload: CustomerHealthFusionProfileUpsert,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await upsert_health_profile(payload, user.id)


@router.post("/health-fusion")
async def health_fusion(
    payload: CustomerHealthFusionRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await fuse_health(payload, user.id)


@router.post("/playbook-suggestions")
async def playbook_suggestions(
    payload: SuccessPlaybookSuggestionRequest,
    user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await suggest_playbooks(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("customer_success.manage")),
):
    return await summary()
