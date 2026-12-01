from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.provenance_integrity.schema import ProvenanceIntegrityRequest
from app.modules.provenance_integrity.service import snapshot,graph_view,summary
router=APIRouter(prefix="/provenance-integrity",tags=["Provenance Integrity"])

@router.post("/snapshots")
async def create(payload:ProvenanceIntegrityRequest,user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await snapshot(payload,user.id)

@router.get("/graphs/{attribution_id}")
async def graph(attribution_id:str,_user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await graph_view(attribution_id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await summary()
