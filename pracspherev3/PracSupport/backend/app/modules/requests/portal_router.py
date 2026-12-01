from datetime import UTC, datetime
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.requests import request_items, service_requests
from app.db.tables.support_ops import (
    attachment_insert,
    attachments_find,
    portal_attachments,
    record_watchers,
)
from app.modules.catalog.schema import (
    CatalogItemListResponse,
)
from app.modules.catalog.service import (
    list_catalog_items,
)
from app.modules.identity.dependencies import (
    require_any_permission,
)
from app.modules.identity.repository import (
    find_user,
)
from app.modules.identity.schema import AuthUser
from app.modules.requests.schema import (
    PortalRequestEditRequest,
    PortalRequestRevisionRequest,
    RequestCreate,
    RequestDetail,
    RequestListResponse,
)
from app.modules.requests.service import (
    create_service_request,
    get_service_request,
    list_service_requests,
)
from app.platform.audit.service import write_audit_event


# States in which the requester may still change the request in
# place; anything further along is a controlled version and changes
# become a linked revision.
REQUEST_DIRECT_EDIT_STATES = {"requested", "pending_customer"}

REQUEST_CLOSED_STATES = {"completed", "cancelled"}


router = APIRouter(
    prefix="/portal",
    tags=["Request Portals"],
)


@router.get(
    "/employee/catalog",
    response_model=CatalogItemListResponse,
)
async def employee_catalog(
    _user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    items, total = await list_catalog_items(
        audience="employee",
        active_only=True,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/employee/requests",
    response_model=RequestDetail,
    status_code=201,
)
async def employee_request(
    payload: RequestCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    payload.requested_for_user_id = user.id
    payload.customer_organization_id = None
    payload.source_persona = "employee"

    return await create_service_request(
        payload,
        actor_id=user.id,
    )


@router.get(
    "/employee/requests",
    response_model=RequestListResponse,
)
async def employee_requests(
    user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    items, total = await list_service_requests(
        requested_for_user_id=
            user.id,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.get(
    "/employee/requests/{number}",
    response_model=RequestDetail,
)
async def employee_request_detail(
    number: str,
    user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    detail = await get_service_request(
        number,
    )

    # Existence of other people's requests must not be probeable.
    # Watchers added by the requester get read access.
    if user.id not in {
        detail.get("requested_by_user_id"),
        detail.get("requested_for_user_id"),
    }:
        watcher = await q.get(
            await current_pg(),
            record_watchers,
            record_watchers.c.record_number == detail["number"],
            record_watchers.c.user_id == user.id,
        )

        if watcher is None:
            raise HTTPException(
                status_code=404,
                detail="Service request not found",
            )

    return detail


async def get_owned_service_request(
    number: str,
    user: AuthUser,
) -> dict[str, Any]:
    """Requester-only access; unknown and foreign requests are 404."""
    detail = await get_service_request(
        number,
    )

    if user.id not in {
        detail.get("requested_by_user_id"),
        detail.get("requested_for_user_id"),
    }:
        raise HTTPException(
            status_code=404,
            detail="Service request not found",
        )

    return detail


@router.patch(
    "/employee/requests/{number}",
    response_model=RequestDetail,
)
async def edit_employee_request(
    number: str,
    payload: PortalRequestEditRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    """Requester direct edit while the request still waits on them."""
    detail = await get_owned_service_request(
        number,
        user,
    )

    if detail.get("state") not in REQUEST_DIRECT_EDIT_STATES:
        raise HTTPException(
            status_code=409,
            detail=(
                "This request is already being processed and can no "
                "longer be edited directly - create a revised version "
                "instead"
            ),
        )

    items = detail.get("request_items") or []

    if not items:
        raise HTTPException(
            status_code=409,
            detail="This request has no editable items",
        )

    now = datetime.now(UTC)

    item = items[0]

    changed: dict[str, Any] = {}

    if payload.variables != item.get("variables"):
        changed["variables"] = payload.variables

    if (
        payload.quantity is not None
        and payload.quantity != item.get("quantity")
    ):
        changed["quantity"] = payload.quantity

    if changed:
        pg = await current_pg()

        await q.update_one(
            pg,
            request_items,
            request_items.c.number == item["number"],
            set_={**changed, "updated_at": now},
        )

        await q.update_one(
            pg,
            service_requests,
            service_requests.c.number == detail["number"],
            set_={"updated_at": now},
        )

        await write_audit_event(
            entity_type="service_request",
            entity_id=detail["number"],
            action="request.requester_edited",
            actor_id=user.id,
            metadata={
                "body": "Request details edited by the requester",
                "changed_fields": sorted(changed),
                "request_item_number": item["number"],
                "author_name": user.display_name,
                "author_persona": user.persona,
            },
        )

    return await get_service_request(
        detail["number"],
    )


@router.post(
    "/employee/requests/{number}/revisions",
    response_model=RequestDetail,
    status_code=201,
)
async def create_employee_request_revision(
    number: str,
    payload: PortalRequestRevisionRequest,
    user: AuthUser = Depends(
        require_any_permission(
            "portal.employee"
        )
    ),
):
    """Create a revised version of a service request under way.

    The original request is never modified; its item, variables and
    attachments are copied onto a new linked request numbered
    <original>-V<n>, which runs the normal approval/fulfilment flow.
    """
    detail = await get_owned_service_request(
        number,
        user,
    )

    if detail.get("state") in REQUEST_DIRECT_EDIT_STATES:
        raise HTTPException(
            status_code=409,
            detail=(
                "This request can still be edited directly - revised "
                "versions are for requests already being processed"
            ),
        )

    items = detail.get("request_items") or []

    if not items:
        raise HTTPException(
            status_code=409,
            detail="This request has no items to copy into a revision",
        )

    revision_root = detail.get("revision_root") or detail["number"]

    pg = await current_pg()

    siblings = await q.find(
        pg,
        service_requests,
        service_requests.c.revision_root == revision_root,
        limit=100,
    )

    open_sibling = next(
        (
            sibling
            for sibling in siblings
            if sibling.get("state") not in REQUEST_CLOSED_STATES
        ),
        None,
    )

    if open_sibling is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"A revised version ({open_sibling['number']}) is "
                "already open for this request"
            ),
        )

    next_revision = 1 + max(
        [1, *(sibling.get("revision") or 1 for sibling in siblings)]
    )

    revision_number = f"{revision_root}-V{next_revision}"

    if await q.exists(
        pg,
        service_requests,
        service_requests.c.number == revision_number,
    ):
        raise HTTPException(
            status_code=409,
            detail="This revision was already created - refresh and retry",
        )

    item = items[0]

    revision = await create_service_request(
        RequestCreate(
            catalog_item_id=item["catalog_item_id"],
            quantity=int(item.get("quantity") or 1),
            variables=item.get("variables") or {},
            requested_for_user_id=user.id,
            customer_organization_id=detail.get(
                "customer_organization_id"
            ),
            source_persona="employee",
        ),
        actor_id=user.id,
        number=revision_number,
    )

    await q.update_one(
        pg,
        service_requests,
        service_requests.c.number == revision_number,
        set_={
            "revision_root": revision_root,
            "revision_of": detail["number"],
            "revision": next_revision,
            "revision_reason": payload.reason,
        },
    )

    # Copy the requester-visible attachments onto the revision.
    attachments = await attachments_find(
        await current_pg(),
        portal_attachments.c.record_number == detail["number"],
        portal_attachments.c.visibility.is_distinct_from("internal"),
        limit=200,
        with_data=True,
    )

    for document in attachments:
        document.pop("_id", None)
        document["record_number"] = revision_number
        document["copied_from_record"] = detail["number"]
        await attachment_insert(await current_pg(), document)

    reason_note = f"Reason: {payload.reason}"

    await write_audit_event(
        entity_type="service_request",
        entity_id=detail["number"],
        action="request.revision_created",
        actor_id=user.id,
        metadata={
            "body": (
                f"Revised version {revision_number} created. "
                f"{reason_note}"
            ),
            "revision_number": revision_number,
            "revision": next_revision,
            "reason": payload.reason,
            "author_name": user.display_name,
            "author_persona": user.persona,
        },
    )

    await write_audit_event(
        entity_type="service_request",
        entity_id=revision_number,
        action="request.revision_created",
        actor_id=user.id,
        metadata={
            "body": (
                f"Created as revision v{next_revision} of "
                f"{detail['number']}. {reason_note}"
            ),
            "revision_of": detail["number"],
            "revision": next_revision,
            "reason": payload.reason,
            "author_name": user.display_name,
            "author_persona": user.persona,
        },
    )

    return await get_service_request(
        revision_number,
    )


@router.get(
    "/client/catalog",
    response_model=CatalogItemListResponse,
)
async def client_catalog(
    _user: AuthUser = Depends(
        require_any_permission(
            "portal.client"
        )
    ),
):
    items, total = await list_catalog_items(
        audience="client",
        active_only=True,
    )

    return {
        "items":
            items,
        "total":
            total,
    }


@router.post(
    "/client/requests",
    response_model=RequestDetail,
    status_code=201,
)
async def client_request(
    payload: RequestCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "portal.client"
        )
    ),
):
    full_user = await find_user(
        user.id,
    )

    if full_user is None:
        raise HTTPException(
            status_code=401,
            detail="User unavailable",
        )

    organization_id = full_user.get(
        "customer_organization_id"
    )

    if not organization_id:
        raise HTTPException(
            status_code=409,
            detail=(
                "Client user is not linked "
                "to a customer organization"
            ),
        )

    payload.requested_for_user_id = user.id
    payload.customer_organization_id = organization_id
    payload.source_persona = "client"

    return await create_service_request(
        payload,
        actor_id=user.id,
    )


@router.get(
    "/client/requests",
    response_model=RequestListResponse,
)
async def client_requests(
    user: AuthUser = Depends(
        require_any_permission(
            "portal.client"
        )
    ),
):
    full_user = await find_user(
        user.id,
    )

    if full_user is None:
        raise HTTPException(
            status_code=401,
            detail="User unavailable",
        )

    organization_id = full_user.get(
        "customer_organization_id"
    )

    if not organization_id:
        raise HTTPException(
            status_code=409,
            detail=(
                "Client user is not linked "
                "to a customer organization"
            ),
        )

    items, total = await list_service_requests(
        customer_organization_id=
            organization_id,
    )

    return {
        "items":
            items,
        "total":
            total,
    }