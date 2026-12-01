from typing import Any

from fastapi import APIRouter, Depends, Query

from app.db.compat import dict_conds
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.compliance import software_inventory as software_inventory_table
from app.modules.devops.service import serialize
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/cmdb/software",
    tags=["Software Inventory"],
)


@router.get("")
async def software_inventory(
    ci_key: str | None = Query(
        default=None
    ),
    search: str | None = Query(
        default=None
    ),
    _user: AuthUser = Depends(
        require_any_permission(
            "cmdb.read",
            "discovery.read",
        )
    ),
):
    query: dict[str, Any] = {}

    if ci_key:
        query[
            "ci_key"
        ] = ci_key.upper()

    if search:
        query[
            "$or"
        ] = [
            {
                "name": {
                    "$regex":
                        search,
                    "$options":
                        "i",
                }
            },
            {
                "publisher": {
                    "$regex":
                        search,
                    "$options":
                        "i",
                }
            },
        ]

    documents = await q.find(
        await current_pg(),
        software_inventory_table,
        *dict_conds(software_inventory_table, query),
        order_by=[software_inventory_table.c.name.asc().nulls_first(), software_inventory_table.c.version.asc().nulls_first()],
        limit=20000,
    )

    return {
        "items": [
            serialize(document) or {}
            for document in documents
        ],
        "total":
            len(
                documents
            ),
    }