from fastapi import APIRouter, Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.service_ops_chain_debugger.schema import ChainSimulationRequest
from app.modules.service_ops_chain_debugger.service import simulate, summary

router = APIRouter(prefix="/service-ops-chain-debugger", tags=["Service Operations Chain Debugger"])


@router.post("/simulate")
async def simulation(payload: ChainSimulationRequest, user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await simulate(payload, user.id)


@router.get("/summary")
async def get_summary(_user: AuthUser = Depends(require_any_permission("support.manage"))):
    return await summary()
