
from fastapi import APIRouter, Depends

from app.modules.data_governance.schema import (
    AuditExportCreate,
    ClassificationCreate,
    FieldEncryptionPolicyCreate,
    ResidencyPolicyCreate,
    RetentionPolicyCreate,
)
from app.modules.data_governance.service import (
    create_audit_export,
    create_classification,
    create_encryption_policy,
    create_residency_policy,
    create_retention_policy,
    list_audit_exports,
    list_policies,
)
from app.modules.identity.dependencies import require_any_permission
from app.modules.identity.schema import AuthUser


router = APIRouter(
    prefix="/data-governance",
    tags=["Data Governance"],
)


@router.get("/policies")
async def policies(
    _user: AuthUser = Depends(
        require_any_permission(
            "data_governance.read"
        )
    ),
):
    return await list_policies()


@router.post(
    "/classifications",
    status_code=201,
)
async def create_classification_endpoint(
    payload: ClassificationCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "data_governance.manage"
        )
    ),
):
    return await create_classification(
        payload,
        user.id,
    )


@router.post(
    "/retention",
    status_code=201,
)
async def create_retention_endpoint(
    payload: RetentionPolicyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "data_governance.manage"
        )
    ),
):
    return await create_retention_policy(
        payload,
        user.id,
    )


@router.post(
    "/residency",
    status_code=201,
)
async def create_residency_endpoint(
    payload: ResidencyPolicyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "data_governance.manage"
        )
    ),
):
    return await create_residency_policy(
        payload,
        user.id,
    )


@router.post(
    "/field-encryption",
    status_code=201,
)
async def create_field_encryption_endpoint(
    payload: FieldEncryptionPolicyCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "data_governance.manage"
        )
    ),
):
    return await create_encryption_policy(
        payload,
        user.id,
    )


@router.get("/audit-exports")
async def audit_exports(
    _user: AuthUser = Depends(
        require_any_permission(
            "audit_export.read"
        )
    ),
):
    items = await list_audit_exports()

    return {
        "items":
            items,
        "total":
            len(items),
    }


@router.post(
    "/audit-exports",
    status_code=201,
)
async def create_audit_export_endpoint(
    payload: AuditExportCreate,
    user: AuthUser = Depends(
        require_any_permission(
            "audit_export.create"
        )
    ),
):
    return await create_audit_export(
        payload,
        user.id,
    )