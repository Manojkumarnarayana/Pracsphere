
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Response,
    UploadFile,
)

from app.modules.delivery.schema import (
    ActivityListResponse,
    CommentCreate,
    CommentListResponse,
    CommentResponse,
    ProjectCreate,
    ProjectListResponse,
    ProjectMemberCreate,
    ProjectMemberListResponse,
    ProjectMemberResponse,
    ProjectResponse,
    ProjectUpdate,
    RecordLinkCreate,
    RecordLinkListResponse,
    RecordLinkResponse,
    WorkItemCreate,
    WorkItemListResponse,
    WorkItemResponse,
    WorkItemUpdate,
)
from app.modules.delivery.service import (
    add_comment,
    add_item_attachment,
    add_project_member,
    add_record_link,
    create_project,
    create_work_item,
    delete_item_attachment,
    get_item_attachment,
    get_project,
    get_work_item,
    list_activity,
    list_comments,
    list_item_attachments,
    list_project_members,
    list_projects,
    list_record_links,
    list_work_items,
    update_project,
    update_work_item,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/delivery",
    tags=["Delivery"],
)


@router.get("/projects", response_model=ProjectListResponse)
async def projects(
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items, total = await list_projects(
        status=status,
        search=search,
    )

    return {"items": items, "total": total}


@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project_endpoint(
    payload: ProjectCreate,
    user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    return await create_project(
        payload,
        actor_id=user.id,
    )


@router.get("/projects/{identifier}", response_model=ProjectResponse)
async def project(
    identifier: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    return await get_project(identifier)


@router.patch("/projects/{identifier}", response_model=ProjectResponse)
async def update_project_endpoint(
    identifier: str,
    payload: ProjectUpdate,
    _user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    return await update_project(
        identifier,
        payload,
    )


@router.get(
    "/projects/{project_key}/members",
    response_model=ProjectMemberListResponse,
)
async def members(
    project_key: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items, total = await list_project_members(
        project_key=project_key,
    )

    return {"items": items, "total": total}


@router.post(
    "/projects/{project_key}/members",
    response_model=ProjectMemberResponse,
    status_code=201,
)
async def add_member(
    project_key: str,
    payload: ProjectMemberCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "delivery.manage_members",
            "delivery.write",
        )
    ),
):
    return await add_project_member(
        project_key=project_key,
        payload=payload,
        actor_id=user.id,
    )


@router.get("/items", response_model=WorkItemListResponse)
async def items(
    project_key: str | None = Query(default=None),
    item_type: str | None = Query(default=None),
    status: str | None = Query(default=None),
    assignee_user_id: str | None = Query(default=None),
    epic_key: str | None = Query(default=None),
    search: str | None = Query(default=None),
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items, total = await list_work_items(
        project_key=project_key,
        item_type=item_type,
        status=status,
        assignee_user_id=assignee_user_id,
        epic_key=epic_key,
        search=search,
    )

    return {"items": items, "total": total}


@router.post("/items", response_model=WorkItemResponse, status_code=201)
async def create_item(
    payload: WorkItemCreate,
    user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    return await create_work_item(
        payload,
        actor_id=user.id,
    )


@router.get("/items/{identifier}", response_model=WorkItemResponse)
async def item(
    identifier: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    return await get_work_item(identifier)


@router.patch("/items/{identifier}", response_model=WorkItemResponse)
async def update_item(
    identifier: str,
    payload: WorkItemUpdate,
    user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    return await update_work_item(
        identifier,
        payload,
        actor_id=user.id,
    )


@router.get(
    "/items/{work_item_key}/comments",
    response_model=CommentListResponse,
)
async def comments(
    work_item_key: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items, total = await list_comments(
        work_item_key=work_item_key,
    )

    return {"items": items, "total": total}


@router.post(
    "/items/{work_item_key}/comments",
    response_model=CommentResponse,
    status_code=201,
)
async def comment(
    work_item_key: str,
    payload: CommentCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "delivery.comment",
            "delivery.write",
        )
    ),
):
    return await add_comment(
        work_item_key=work_item_key,
        payload=payload,
        actor_id=user.id,
    )


@router.get(
    "/items/{work_item_key}/activity",
    response_model=ActivityListResponse,
)
async def activity(
    work_item_key: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items, total = await list_activity(
        work_item_key=work_item_key,
    )

    return {"items": items, "total": total}


@router.get("/items/{work_item_key}/attachments")
async def item_attachments(
    work_item_key: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    items = await list_item_attachments(
        work_item_key=work_item_key,
    )

    return {"items": items, "total": len(items)}


@router.post(
    "/items/{work_item_key}/attachments",
    status_code=201,
)
async def upload_item_attachment(
    work_item_key: str,
    file: UploadFile = File(...),
    user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    data = await file.read()

    return await add_item_attachment(
        work_item_key=work_item_key,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
        actor_id=user.id,
        actor_name=user.display_name,
    )


@router.get("/items/{work_item_key}/attachments/{attachment_id}")
async def download_item_attachment(
    work_item_key: str,
    attachment_id: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    document = await get_item_attachment(
        work_item_key=work_item_key,
        attachment_id=attachment_id,
    )

    filename = str(document.get("filename", "attachment")).replace('"', "")

    return Response(
        content=bytes(document["data"]),
        media_type=document.get("content_type")
        or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.delete(
    "/items/{work_item_key}/attachments/{attachment_id}",
    status_code=204,
)
async def remove_item_attachment(
    work_item_key: str,
    attachment_id: str,
    user: AuthUser = Depends(require_any_permission("delivery.write")),
):
    await delete_item_attachment(
        work_item_key=work_item_key,
        attachment_id=attachment_id,
        actor_id=user.id,
    )


@router.get(
    "/items/{work_item_key}/support-attachments/{attachment_id}"
)
async def download_linked_support_attachment(
    work_item_key: str,
    attachment_id: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    """A PUBLIC attachment of a support record linked to this work
    item — the deliberate safe projection for developers. Internal
    agent evidence stays 404 regardless of the id, and (DB11.17) the
    attachment must belong to a record actually linked to THIS work
    item: the work-item key + attachment id pair is validated, an
    attachment id alone never fetches a file."""

    item = await get_work_item(work_item_key)

    from app.db.base import is_object_id

    if not isinstance(attachment_id, str) or not is_object_id(attachment_id):
        raise HTTPException(
            status_code=404,
            detail="Attachment not found",
        )

    from app.db import query as q
    from app.db.engine import current_pg
    from app.db.tables.delivery import item_links
    from app.db.tables.support_ops import attachment_get, portal_attachments

    linked_numbers = [
        link["itsm_record_number"]
        for link in await q.find(
            await current_pg(),
            item_links,
            item_links.c.work_item_key == item["key"],
        )
    ]

    document = await attachment_get(
        await current_pg(),
        portal_attachments.c.id == attachment_id,
        portal_attachments.c.visibility == "public",
        portal_attachments.c.record_number.in_(linked_numbers),
    )

    if document is None:
        raise HTTPException(status_code=404, detail="Attachment not found")

    link = await q.get(
        await current_pg(),
        item_links,
        item_links.c.work_item_key == work_item_key,
        item_links.c.itsm_record_number == document.get("record_number"),
    )

    if link is None:
        raise HTTPException(status_code=404, detail="Attachment not found")

    filename = str(document.get("filename", "attachment")).replace('"', "")

    return Response(
        content=bytes(document["data"]),
        media_type=document.get("content_type")
        or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get("/items/{work_item_key}/support-records")
async def item_support_records(
    work_item_key: str,
    _user: AuthUser = Depends(require_any_permission("delivery.read")),
):
    """Developer-safe projections of the support records linked to
    one work item (the ticket→work relation read from the delivery
    side). Deliberately excludes internal notes, escalation history
    and customer identifiers — engineering context only."""

    from app.modules.delivery.bridge import (
        linked_support_records_for_item,
    )

    await get_work_item(work_item_key)

    items = await linked_support_records_for_item(
        work_item_key,
    )

    return {"items": items, "total": len(items)}


@router.get("/links", response_model=RecordLinkListResponse)
async def links(
    work_item_key: str | None = Query(default=None),
    itsm_record_number: str | None = Query(default=None),
    _user: AuthUser = Depends(
        require_any_permission(
            "delivery.read",
            "incidents.read",
            "requests.read",
        )
    ),
):
    items, total = await list_record_links(
        work_item_key=work_item_key,
        itsm_record_number=itsm_record_number,
    )

    return {"items": items, "total": total}


@router.post("/links", response_model=RecordLinkResponse, status_code=201)
async def create_link(
    payload: RecordLinkCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "delivery.link",
            "delivery.write",
        )
    ),
):
    return await add_record_link(
        payload=payload,
        actor_id=user.id,
    )