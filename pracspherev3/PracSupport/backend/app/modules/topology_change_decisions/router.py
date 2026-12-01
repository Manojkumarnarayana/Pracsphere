from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.topology_change_decisions.schema import TopologyChangeDecisionCreate
from app.modules.topology_change_decisions.service import decide,summary
router=APIRouter(prefix="/topology-change-decisions",tags=["Topology Change Decisions"])

@router.post("/decisions")
async def decision(payload:TopologyChangeDecisionCreate,user:AuthUser=Depends(require_any_permission("incident.manage"))):
    return await decide(payload,user.id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("incident.read"))):
    return await summary()
