
from fastapi import APIRouter, Depends

from app.modules.ediscovery_export.schema import EDiscoveryExportCreate
from app.modules.ediscovery_export.service import create_export_job
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.ediscovery_export import ediscovery_export_jobs


router = APIRouter(
    prefix="/legal/ediscovery-exports",
    tags=["eDiscovery Exports"],
)


@router.get("")
async def list_exports(
    _user: AuthUser = Depends(
        require_any_permission("ediscovery.export")
    ),
):
    pg = await current_pg()
    items = await q.find(pg, ediscovery_export_jobs, order_by=ediscovery_export_jobs.c.created_at.desc().nulls_last(), limit=10000)

    return {
        "items": [
            {
                **{
                    key: value
                    for key, value in item.items()
                    if key != "_id"
                },
                "id": str(item["_id"]),
            }
            for item in items
        ],
        "total": len(items),
    }


@router.post(
    "",
    status_code=201,
)
async def create_export(
    payload: EDiscoveryExportCreate,
    user: AuthUser = Depends(
        require_any_permission("ediscovery.export")
    ),
):
    return await create_export_job(
        payload,
        user.id,
    )