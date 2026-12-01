from fastapi import APIRouter, Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.topology_evidence_packs.schema import TopologyEvidencePackRequest
from app.modules.topology_evidence_packs.service import build, summary

router = APIRouter(prefix="/topology-evidence-packs", tags=["Topology Evidence Packs"])


@router.post("/build")
async def build_pack(payload: TopologyEvidencePackRequest, user: AuthUser = Depends(require_any_permission("incident.manage"))):
    return await build(payload, user.id)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("incident.read"))):
    return await summary()
