"""Pydantic models shared by the platform routers."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, field_serializer

T = TypeVar("T")


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    @field_serializer("*", when_used="json", check_fields=False)
    def _ser(self, v: Any) -> Any:  # timestamps always as ISO-8601 with Z
        if isinstance(v, datetime):
            return v.isoformat().replace("+00:00", "Z")
        return v


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class UserOut(APIModel):
    id: uuid.UUID
    pracauth_user_id: str
    email: str
    display_name: str
    level: str
    tenant_id: str


class SessionOut(BaseModel):
    status: str = "authenticated"
    access_token: str
    refresh_token: str | None = None
    expires_in: int | None = None
    user: UserOut


class TicketIn(BaseModel):
    ticket: str


class RefreshIn(BaseModel):
    refresh_token: str


class AuditOut(APIModel):
    id: uuid.UUID
    ts: datetime
    actor_name: str
    actor_kind: str
    action: str
    entity_type: str
    entity_id: str
    entity_label: str
    party_id: str | None
    summary: str
