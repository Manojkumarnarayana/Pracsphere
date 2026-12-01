from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.topology_graph_intelligence.schema import GraphViewRequest,CriticalityRequest
from app.modules.topology_graph_intelligence.service import graph_view,criticality,summary
router=APIRouter(prefix="/topology-graph-intelligence",tags=["Topology Graph Intelligence"])

@router.post("/graph-view")
async def graph(payload:GraphViewRequest,user:AuthUser=Depends(require_any_permission("incident.manage"))):
    return await graph_view(payload,user.id)

@router.post("/criticality")
async def critical(payload:CriticalityRequest,user:AuthUser=Depends(require_any_permission("incident.manage"))):
    return await criticality(payload,user.id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("incident.read"))):
    return await summary()
