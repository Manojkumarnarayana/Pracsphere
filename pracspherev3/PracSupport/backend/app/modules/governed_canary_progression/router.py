from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.governed_canary_progression.schema import CanaryHealthCheckCreate,CanaryProgressRequest
from app.modules.governed_canary_progression.service import record_health,progress,summary
router=APIRouter(prefix="/governed-canary-progression",tags=["Governed Canary Progression"])

@router.post("/health-checks")
async def health(payload:CanaryHealthCheckCreate,user:AuthUser=Depends(require_any_permission("support.manage"))):
    return await record_health(payload,user.id)

@router.post("/progress")
async def progress_canary(payload:CanaryProgressRequest,user:AuthUser=Depends(require_any_permission("support.manage"))):
    return await progress(payload,user.id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("support.manage"))):
    return await summary()
