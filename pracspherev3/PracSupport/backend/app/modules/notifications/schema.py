from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NotificationPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    event_types: list[str] = Field(default_factory=list)
    severities: list[str] = Field(default_factory=list)
    channel: Literal[
        "internal",
        "webhook",
    ] = "internal"
    target_type: Literal[
        "user",
        "group",
        "oncall_schedule",
    ] = "oncall_schedule"
    target_key: str = Field(min_length=1, max_length=500)
    webhook_url: str | None = Field(default=None, max_length=2000)
    active: bool = True


class NotificationPolicyResponse(BaseModel):
    id: str
    key: str
    name: str
    event_types: list[str]
    severities: list[str]
    channel: str
    target_type: str
    target_key: str
    webhook_url: str | None = None
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class NotificationPolicyListResponse(BaseModel):
    items: list[NotificationPolicyResponse]
    total: int


class NotificationResponse(BaseModel):
    id: str
    event_type: str
    severity: str | None = None
    channel: str
    target_type: str
    target_key: str
    resolved_user_id: str | None = None
    title: str
    message: str
    state: str
    source_type: str
    source_id: str
    created_at: datetime
    delivered_at: datetime | None = None
    read_at: datetime | None = None


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int