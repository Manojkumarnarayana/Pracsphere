
from app.db.base import is_object_id
from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.modules.federated_login.schema import (
    MetadataRefreshRequest,
    OidcCallbackRequest,
    OidcStartRequest,
    SamlAcsRequest,
    ScimRoleMappingCreate,
)
from app.modules.federated_login.service import (
    complete_oidc,
    complete_saml,
    refresh_metadata,
    start_oidc,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser
from app.modules.identity_federation.service import resolve_scim_context
from app.db import query as q
from app.db.engine import current_pg
from app.db.compat import conds, order, raw_get, update_args
from app.db.tables.federated_login import (
    federation_auth_transactions,
    scim_audit,
    scim_group_role_mappings,
    scim_groups,
)


router = APIRouter(
    prefix="/federation-login",
    tags=["Federated Login"],
)


async def _tenant_from_header(
    tenant_key: str | None,
):
    if not tenant_key:
        raise HTTPException(
            status_code=400,
            detail="X-PracSupport-Tenant header is required",
        )

    from app.modules.tenancy.service import get_active_tenant

    tenant = await get_active_tenant(tenant_key)

    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found")

    return tenant


@router.post("/oidc/start")
async def oidc_start(
    payload: OidcStartRequest,
    x_pracsupport_tenant: str | None = Header(
        default=None,
        alias="X-PracSupport-Tenant",
    ),
):
    from app.modules.tenancy.scope import tenant_scope

    tenant = await _tenant_from_header(
        x_pracsupport_tenant,
    )

    with tenant_scope(
        str(tenant["_id"]),
        tenant["key"],
        user_id="federation-public",
        workspace_role="public",
    ):
        return await start_oidc(
            payload.provider_key,
            payload.redirect_uri,
        )


@router.post("/oidc/callback")
async def oidc_callback(
    payload: OidcCallbackRequest,
):
    pg = await current_pg()
    # public callback: the transaction (found by its secret state) is what binds the tenant
    transaction = await raw_get(
        pg,
        federation_auth_transactions,
        federation_auth_transactions.c.state == payload.state,
        federation_auth_transactions.c.protocol == "oidc",
        federation_auth_transactions.c.consumed.is_(False),
    )

    if transaction is None:
        raise HTTPException(
            status_code=401,
            detail="OIDC transaction invalid",
        )

    tenant_id = str(transaction.get("tenant_id", ""))
    tenant_key = str(transaction.get("tenant_key", ""))

    if not tenant_id or not tenant_key:
        raise HTTPException(
            status_code=401,
            detail="OIDC transaction is not tenant-bound",
        )

    return await complete_oidc(
        tenant_id,
        tenant_key,
        payload.state,
        payload.code,
        payload.redirect_uri,
    )


@router.post("/saml/acs")
async def saml_acs(
    request: Request,
    payload: SamlAcsRequest,
    x_pracsupport_tenant: str | None = Header(
        default=None,
        alias="X-PracSupport-Tenant",
    ),
):
    tenant = await _tenant_from_header(
        x_pracsupport_tenant,
    )

    return await complete_saml(
        str(tenant["_id"]),
        tenant["key"],
        payload.provider_key,
        payload.saml_response,
        str(request.url),
    )


@router.post("/saml/{tenant_key}/{provider_key}/acs")
async def saml_browser_acs(
    request: Request,
    tenant_key: str,
    provider_key: str,
):
    tenant = await _tenant_from_header(
        tenant_key,
    )

    form = await request.form()
    saml_response = str(
        form.get(
            "SAMLResponse",
            "",
        )
    )

    if not saml_response:
        raise HTTPException(
            status_code=400,
            detail="SAMLResponse form field is required",
        )

    return await complete_saml(
        str(tenant["_id"]),
        tenant["key"],
        provider_key,
        saml_response,
        str(request.url),
    )


@router.post("/metadata/refresh")
async def refresh(
    payload: MetadataRefreshRequest,
    _user: AuthUser = Depends(
        require_any_permission("federation.manage")
    ),
):
    return await refresh_metadata(
        payload.provider_key,
    )


@router.get("/scim-group-role-mappings")
async def mappings(
    _user: AuthUser = Depends(
        require_any_permission("scim.manage")
    ),
):
    pg = await current_pg()
    items = await q.find(pg, scim_group_role_mappings, *conds(scim_group_role_mappings, {}), order_by=order(scim_group_role_mappings, [("group_name", 1)]), limit=10000)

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
    "/scim-group-role-mappings",
    status_code=201,
)
async def create_mapping(
    payload: ScimRoleMappingCreate,
    user: AuthUser = Depends(
        require_any_permission("scim.manage")
    ),
):
    pg = await current_pg()
    from datetime import UTC, datetime

    now = datetime.now(UTC)

    result = await q.insert(pg, scim_group_role_mappings, {
            "group_name": payload.group_name.strip(),
            "role_keys": sorted(
                {
                    role.lower()
                    for role in payload.role_keys
                }
            ),
            "workspace_role": payload.workspace_role,
            "active": payload.active,
            "created_by": user.id,
            "created_at": now,
            "updated_at": now,
        })

    item = await q.get(pg, scim_group_role_mappings, *conds(scim_group_role_mappings, {"_id": result["_id"]}))

    return {
        **{
            key: value
            for key, value in item.items()
            if key != "_id"
        },
        "id": str(item["_id"]),
    }


scim_extension_router = APIRouter(
    prefix="/scim/v2",
    tags=["SCIM"],
)


@scim_extension_router.patch("/Groups/{group_id}")
async def patch_group(
    group_id: str,
    payload: dict,
    authorization: str = Header(default=""),
):
    from datetime import UTC, datetime

    tenant_id, tenant_key = await resolve_scim_context(
        authorization,
    )

    from app.modules.tenancy.scope import tenant_scope

    with tenant_scope(tenant_id, tenant_key, user_id="scim", workspace_role="public"):
        return await _patch_group(group_id, payload, tenant_id, tenant_key)


async def _patch_group(group_id: str, payload: dict, tenant_id: str, tenant_key: str):
    from datetime import UTC, datetime

    pg = await current_pg()

    if not is_object_id(group_id):
        raise HTTPException(status_code=404, detail="SCIM group not found")

    group = await q.get(pg, scim_groups, *conds(scim_groups, {
            "_id": group_id,
            "tenant_id": tenant_id,
        }))

    if group is None:
        raise HTTPException(status_code=404, detail="SCIM group not found")

    display_name = group.get("displayName")
    members = list(group.get("members", []))

    for operation in payload.get("Operations", []):
        op = str(operation.get("op", "")).lower()
        path = str(operation.get("path", "")).lower()
        value = operation.get("value")

        if path == "displayname" and op in {"replace", "add"}:
            display_name = str(value)

        elif path.startswith("members") and op in {"replace", "add"}:
            incoming = value if isinstance(value, list) else [value]
            incoming = [
                item
                for item in incoming
                if isinstance(item, dict) and item.get("value")
            ]

            if op == "replace":
                members = incoming
            else:
                existing = {
                    item.get("value")
                    for item in members
                    if isinstance(item, dict)
                }
                members.extend(
                    [
                        item
                        for item in incoming
                        if item.get("value") not in existing
                    ]
                )

        elif path.startswith("members") and op == "remove":
            remove_id = (
                value.get("value")
                if isinstance(value, dict)
                else None
            )

            if remove_id:
                members = [
                    item
                    for item in members
                    if item.get("value") != remove_id
                ]
            else:
                members = []

    now = datetime.now(UTC)

    await q.update_one(pg, scim_groups, *conds(scim_groups, {"_id": group["_id"]}), **update_args(scim_groups, {
            "$set": {
                "displayName": display_name,
                "members": members,
                "updated_at": now,
            }
        }))

    mapping = await q.get(pg, scim_group_role_mappings, *conds(scim_group_role_mappings, {
            "group_name": display_name,
            "active": True,
        }))

    if mapping:
        for member in members:
            member_id = str(member.get("value", ""))

            if not is_object_id(member_id):
                continue

            from app.db.tables.identity import tenant_memberships as tm, users

            user = await q.get_by_id(pg, users, member_id)

            if user is None:
                continue

            role_keys = sorted(
                set(
                    (user.get("role_keys", []) or [])
                    +
                    mapping.get("role_keys", [])
                )
            )

            await q.update_one(
                pg,
                users,
                users.c.id == str(user["_id"]),
                set_={
                    "role_keys": role_keys,
                    "updated_at": now,
                },
            )

            if mapping.get("workspace_role"):
                await q.update_one(
                    pg,
                    tm,
                    tm.c.tenant_id == tenant_id,
                    tm.c.user_id == member_id,
                    set_={
                        "workspace_role": mapping["workspace_role"],
                        "updated_at": now,
                    },
                )

    await q.insert(pg, scim_audit, {
            "tenant_id": tenant_id,
            "tenant_key": tenant_key,
            "operation": "group.patch",
            "resource_id": group_id,
            "created_at": now,
        })

    return {
        "schemas": [
            "urn:ietf:params:scim:schemas:core:2.0:Group"
        ],
        "id": group_id,
        "displayName": display_name,
        "members": members,
    }