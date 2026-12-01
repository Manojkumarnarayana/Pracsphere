from fastapi import APIRouter,Depends
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.success_campaign_tasks.schema import CampaignTaskGenerateRequest,CampaignTaskUpdate
from app.modules.success_campaign_tasks.service import generate_tasks,update_task,outcome_snapshot,summary
router=APIRouter(prefix="/success-campaign-tasks",tags=["Success Campaign Tasks"])

@router.post("/generate")
async def generate(payload:CampaignTaskGenerateRequest,user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await generate_tasks(payload,user.id)

@router.post("/update")
async def update(payload:CampaignTaskUpdate,user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await update_task(payload,user.id)

@router.post("/runs/{execution_run_id}/outcome")
async def outcome(execution_run_id:str,user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await outcome_snapshot(execution_run_id,user.id)

@router.get("/summary")
async def get_summary(_user:AuthUser=Depends(require_any_permission("customer_success.manage"))):
    return await summary()
