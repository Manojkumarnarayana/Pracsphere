
from fastapi import APIRouter, Depends

from app.modules.developer_webhooks.schema import (
    ApiVersionCreate,
    SdkManifestCreate,
    WebhookCreate,
)
from app.modules.developer_webhooks.service import (
    create_sdk_manifest,
    create_webhook,
    enqueue_event,
    upsert_api_version,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.developer_webhooks import developer_webhook_deliveries


router = APIRouter(
    prefix="/developer-platform",
    tags=["Developer Platform"],
)


@router.post(
    "/webhooks",
    status_code=201,
)
async def webhook(
    payload: WebhookCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.manage"
        )
    ),
):
    return await create_webhook(
        payload,
        user.id,
    )


@router.post("/webhooks/test-event")
async def test_event(
    payload: dict,
    _user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.manage"
        )
    ),
):
    return await enqueue_event(
        str(
            payload.get(
                "event_type",
                "developer.test",
            )
        ),
        dict(
            payload.get(
                "payload",
                {},
            )
        ),
    )


@router.get("/webhooks/deliveries")
async def deliveries(
    _user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.read"
        )
    ),
):
    pg = await current_pg()
    items = await q.find(pg, developer_webhook_deliveries, order_by=developer_webhook_deliveries.c.created_at.desc(), limit=1000)

    return {
        "items": [
            {
                **{
                    key: value
                    for key, value in item.items()
                    if key != "_id"
                },
                "id":
                    str(
                        item[
                            "_id"
                        ]
                    ),
            }
            for item in items
        ],
        "total":
            len(items),
    }


@router.post(
    "/versions",
    status_code=201,
)
async def version(
    payload: ApiVersionCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.manage"
        )
    ),
):
    return await upsert_api_version(
        payload,
        user.id,
    )


@router.post(
    "/sdk-manifests",
    status_code=201,
)
async def sdk_manifest(
    payload: SdkManifestCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.manage"
        )
    ),
):
    return await create_sdk_manifest(
        payload,
        user.id,
    )


@router.get("/openapi")
async def openapi_metadata(
    _user: AuthUser = Depends(
        require_any_permission(
            "developer_platform.read"
        )
    ),
):
    return {
        "openapi_url":
            "/openapi.json",
        "docs_url":
            "/docs",
        "redoc_url":
            "/redoc",
        "public_api_base":
            "/api/v1/public-api/v1",
    }