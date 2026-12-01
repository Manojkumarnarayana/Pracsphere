from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.delivery_resilience.schema import CircuitBreakerProfileUpsert
from app.modules.delivery_resilience.service import upsert_profile,summary
router=APIRouter(prefix="/delivery-resilience",tags=["Delivery Resilience"])

@router.post("/circuit-breakers")
async def breaker(payload:CircuitBreakerProfileUpsert,user:AuthUser=Depends(require_any_permission("support.manage"))):
    return await upsert_profile(payload,user.id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("support.manage"))):
    return await summary()
