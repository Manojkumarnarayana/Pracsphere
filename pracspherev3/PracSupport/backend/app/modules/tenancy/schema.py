from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TenantCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=80,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    slug: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9-]+$",
    )
    residency_region: str = Field(default="IN", max_length=80)
    active: bool = True


class TenantResponse(BaseModel):
    id: str
    key: str
    name: str
    slug: str
    residency_region: str
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class TenantListResponse(BaseModel):
    items: list[TenantResponse]
    total: int


class MembershipCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    tenant_key: str = Field(min_length=2, max_length=80)
    user_id: str = Field(min_length=1, max_length=160)
    workspace_role: Literal[
        "tenant_admin",
        "workspace_admin",
        "member",
        "viewer",
    ] = "member"
    default_workspace: bool = False
    active: bool = True


class MembershipResponse(BaseModel):
    id: str
    tenant_id: str
    tenant_key: str
    user_id: str
    workspace_role: str
    default_workspace: bool
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class MembershipListResponse(BaseModel):
    items: list[MembershipResponse]
    total: int


class TenantContextResponse(BaseModel):
    tenant_id: str
    tenant_key: str
    tenant_name: str
    workspace_role: str
    default_workspace: bool