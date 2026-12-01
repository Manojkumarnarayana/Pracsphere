
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.proactive_customer_ops.schema import (
    NpsCampaignCreate,
    SurveyAutomationRuleCreate,
)
from app.modules.proactive_customer_ops.service import (
    create_nps_campaign,
    create_survey_rule,
    predict_sla_breaches,
    process_survey_automation,
)


router = APIRouter(
    prefix="/proactive-customer-ops",
    tags=["Proactive Customer Operations"],
)


@router.post(
    "/survey-rules",
    status_code=201,
)
async def survey_rule(
    payload: SurveyAutomationRuleCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "proactive_ops.manage"
        )
    ),
):
    return await create_survey_rule(
        payload,
        user.id,
    )


@router.post(
    "/nps-campaigns",
    status_code=201,
)
async def campaign(
    payload: NpsCampaignCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "proactive_ops.manage"
        )
    ),
):
    return await create_nps_campaign(
        payload,
        user.id,
    )


@router.post("/sla-predict")
async def predict(
    _user: AuthUser = Depends(
        require_any_permission(
            "proactive_ops.read"
        )
    ),
):
    items = await predict_sla_breaches()

    return {
        "items":
            items,
        "total":
            len(items),
    }


@router.post("/survey-automation")
async def automate_surveys(
    _user: AuthUser = Depends(
        require_any_permission(
            "proactive_ops.manage"
        )
    ),
):
    return await process_survey_automation()