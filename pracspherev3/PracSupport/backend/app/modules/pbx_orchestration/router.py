
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.pbx_orchestration.schema import (
    PbxApplyCreate,
    PbxApplyDecision,
    PbxDesiredStateCreate,
)
from app.modules.pbx_orchestration.service import (
    create_apply_job,
    decide_apply_job,
    upsert_desired_state,
)


router = APIRouter(
    prefix="/pbx",
    tags=["PBX Orchestration"],
)


@router.put("/desired-states/{key}")
async def desired_state(
    key: str,
    payload: PbxDesiredStateCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "pbx.manage"
        )
    ),
):
    payload.key = key.upper()

    return await upsert_desired_state(
        payload,
        user.id,
    )


@router.post("/apply-jobs", status_code=201)
async def apply_job(
    payload: PbxApplyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "pbx.manage"
        )
    ),
):
    return await create_apply_job(
        payload,
        user.id,
    )


@router.post("/apply-jobs/{job_id}/decision")
async def apply_decision(
    job_id: str,
    payload: PbxApplyDecision,
    user: AuthUser = Depends(
        require_any_permission(
            "pbx.approve"
        )
    ),
):
    return await decide_apply_job(
        job_id,
        payload,
        user.id,
    )