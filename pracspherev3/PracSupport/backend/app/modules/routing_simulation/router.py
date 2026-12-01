
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.routing_simulation.schema import (
    RoutingSimulationPolicyUpsert,
    RoutingSimulationRequest,
)
from app.modules.routing_simulation.service import (
    simulate,
    summary,
    upsert_policy,
)


router = APIRouter(
    prefix="/routing-simulation",
    tags=["Routing Simulation"],
)


@router.post("/policies")
async def policy(
    payload: RoutingSimulationPolicyUpsert,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await upsert_policy(payload, user.id)


@router.post("/simulate")
async def run_simulation(
    payload: RoutingSimulationRequest,
    user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await simulate(payload, user.id)


@router.get("/summary")
async def get_summary(
    _user: AuthUser = Depends(require_any_permission("support.manage")),
):
    return await summary()
