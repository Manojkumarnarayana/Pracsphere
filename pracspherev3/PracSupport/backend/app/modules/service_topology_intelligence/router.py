
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.service_topology_intelligence.schema import (
    BlastRadiusRequest,
    TopologySnapshotRequest,
)
from app.modules.service_topology_intelligence.service import (
    blast_radius,
    recent,
    snapshot,
)


router = APIRouter(
    prefix="/service-topology-intelligence",
    tags=["Service Topology Intelligence"],
)


@router.post("/snapshots")
async def topology_snapshot(
    payload: TopologySnapshotRequest,
    user: AuthUser = Depends(require_any_permission("incident.manage")),
):
    return await snapshot(payload, user.id)


@router.post("/blast-radius")
async def calculate_blast_radius(
    payload: BlastRadiusRequest,
    user: AuthUser = Depends(require_any_permission("incident.manage")),
):
    return await blast_radius(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("incident.read")),
):
    return await recent()
