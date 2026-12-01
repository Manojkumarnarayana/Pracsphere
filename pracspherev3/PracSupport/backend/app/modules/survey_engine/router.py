
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.survey_engine.schema import (
    SurveyDefinitionCreate,
    SurveyInviteCreate,
    SurveyResponseCreate,
)
from app.modules.survey_engine.service import (
    create_definition,
    create_invitation,
    submit_response,
    survey_summary,
)


router = APIRouter(
    prefix="/surveys",
    tags=["Surveys"],
)


@router.post(
    "/definitions",
    status_code=201,
)
async def definition(
    payload: SurveyDefinitionCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "surveys.manage"
        )
    ),
):
    return await create_definition(
        payload,
        user.id,
    )


@router.post(
    "/invitations",
    status_code=201,
)
async def invitation(
    payload: SurveyInviteCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "surveys.manage"
        )
    ),
):
    return await create_invitation(
        payload,
        user.id,
    )


@router.get("/summary")
async def summary(
    survey_key: str | None = None,
    _user: AuthUser = Depends(
        require_any_permission(
            "surveys.read"
        )
    ),
):
    return {
        "items":
            await survey_summary(
                survey_key,
            )
    }


public_router = APIRouter(
    prefix="/survey-public",
    tags=["Public Survey"],
)


@public_router.post("/respond")
async def respond(
    payload: SurveyResponseCreate,
):
    return await submit_response(
        payload,
    )