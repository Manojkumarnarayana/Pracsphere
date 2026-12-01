
from fastapi import APIRouter, Depends, Query

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.secops.schema import (
    SecurityIncidentCreate,
    SecurityIncidentListResponse,
    SecurityIncidentResponse,
    SecurityIncidentLifecycleResponse,
    SecurityIncidentTransition,
    ThreatDetectionRuleCreate,
    ThreatDetectionRuleListResponse,
    ThreatDetectionRuleResponse,
    ThreatFindingListResponse,
)
from app.modules.secops.service import (
    create_detection_rule,
    create_security_incident,
    evaluate_all_detection_rules,
    list_detection_rules,
    list_security_incidents,
    list_threat_findings,
    get_security_incident_lifecycle,
    transition_security_incident,
)


router = APIRouter(
    prefix="/security/secops",
    tags=["Security Operations"],
)


@router.get(
    "/detection-rules",
    response_model=ThreatDetectionRuleListResponse,
)
async def detection_rules(
    _user: AuthUser = Depends(
        require_any_permission(
            "secops.read"
        )
    ),
):
    items, total = await list_detection_rules()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/detection-rules",
    response_model=ThreatDetectionRuleResponse,
    status_code=201,
)
async def create_rule(
    payload: ThreatDetectionRuleCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "secops.write"
        )
    ),
):
    return await create_detection_rule(
        payload,
        actor_id=
            user.id,
    )


@router.post(
    "/evaluate",
)
async def evaluate(
    _user: AuthUser = Depends(
        require_any_permission(
            "secops.write"
        )
    ),
):
    return {
        "items":
            await evaluate_all_detection_rules()
    }


@router.get(
    "/findings",
    response_model=ThreatFindingListResponse,
)
async def findings(
    state: str | None = Query(
        default="open"
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "secops.read"
        )
    ),
):
    items, total = await list_threat_findings(
        state=
            state,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.get(
    "/incidents",
    response_model=SecurityIncidentListResponse,
)
async def incidents(
    _user: AuthUser = Depends(
        require_any_permission(
            "secops.read"
        )
    ),
):
    items, total = await list_security_incidents()

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/incidents",
    response_model=SecurityIncidentResponse,
    status_code=201,
)
async def create_incident(
    payload: SecurityIncidentCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "secops.write"
        )
    ),
):
    return await create_security_incident(
        payload,
        actor_id=
            user.id,
    )


@router.get(
    "/incidents/{number}/lifecycle",
    response_model=SecurityIncidentLifecycleResponse,
)
async def incident_lifecycle(
    number: str,
    user: AuthUser = Depends(
        require_any_permission(
            "secops.read",
            "secops.write",
        )
    ),
):
    return await get_security_incident_lifecycle(
        number=number,
    )


@router.post(
    "/incidents/{number}/transition",
    response_model=SecurityIncidentResponse,
)
async def transition(
    number: str,
    payload: SecurityIncidentTransition,
    user: AuthUser = Depends(
        require_any_permission(
            "secops.write"
        )
    ),
):
    return await transition_security_incident(
        number=
            number,
        payload=
            payload,
        actor_id=
            user.id,
    )