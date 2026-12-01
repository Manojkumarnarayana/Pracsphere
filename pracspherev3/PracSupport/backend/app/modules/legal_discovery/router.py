
from fastapi import APIRouter, Depends

from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.legal_discovery.schema import (
    EDiscoverySearchRequest,
    LegalHoldCreate,
    LegalMatterCreate,
)
from app.modules.legal_discovery.service import (
    create_hold,
    create_matter,
    ediscovery_search,
    list_holds,
    list_matters,
    preserve_hold,
)


router = APIRouter(
    prefix="/legal",
    tags=["Legal Hold & eDiscovery"],
)


@router.get("/matters")
async def matters(
    _user: AuthUser = Depends(
        require_any_permission(
            "legal.read"
        )
    ),
):
    items = await list_matters()

    return {
        "items":
            items,
        "total":
            len(items),
    }


@router.post(
    "/matters",
    status_code=201,
)
async def create_matter_endpoint(
    payload: LegalMatterCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "legal.manage"
        )
    ),
):
    return await create_matter(
        payload,
        user.id,
    )


@router.get("/holds")
async def holds(
    _user: AuthUser = Depends(
        require_any_permission(
            "legal.read"
        )
    ),
):
    items = await list_holds()

    return {
        "items":
            items,
        "total":
            len(items),
    }


@router.post(
    "/holds",
    status_code=201,
)
async def create_hold_endpoint(
    payload: LegalHoldCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "legal.manage"
        )
    ),
):
    return await create_hold(
        payload,
        user.id,
    )


@router.post("/holds/{hold_id}/preserve")
async def preserve(
    hold_id: str,
    _user: AuthUser = Depends(
        require_any_permission(
            "legal.manage"
        )
    ),
):
    return await preserve_hold(
        hold_id=
            hold_id,
    )


@router.post("/ediscovery/search")
async def search(
    payload: EDiscoverySearchRequest,
    _user: AuthUser = Depends(
        require_any_permission(
            "ediscovery.search"
        )
    ),
):
    items = await ediscovery_search(
        query=
            payload.query,
        sources=(
            payload.sources
            or
            None
        ),
        limit=
            payload.limit,
    )

    return {
        "query":
            payload.query,
        "items":
            items,
        "total":
            len(items),
    }