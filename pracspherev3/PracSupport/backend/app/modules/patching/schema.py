from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PatchPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    ci_keys: list[str] = Field(default_factory=list)
    severities: list[str] = Field(
        default_factory=lambda: [
            "critical",
            "high",
        ]
    )
    maintenance_window: str | None = Field(default=None, max_length=250)
    approval_required: bool = True
    reboot_allowed: bool = False
    active: bool = True


class PatchPolicyResponse(BaseModel):
    id: str
    key: str
    name: str
    ci_keys: list[str]
    severities: list[str]
    maintenance_window: str | None = None
    approval_required: bool
    reboot_allowed: bool
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class PatchPolicyListResponse(BaseModel):
    items: list[PatchPolicyResponse]
    total: int


class PatchJobCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    policy_key: str = Field(min_length=2, max_length=100)
    ci_key: str = Field(min_length=2, max_length=80)
    vulnerability_finding_keys: list[str] = Field(default_factory=list)
    package_commands: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=10000)


class PatchDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=10000)


class PatchJobResponse(BaseModel):
    id: str
    number: str
    policy_key: str
    ci_key: str
    vulnerability_finding_keys: list[str]
    package_commands: list[str]
    notes: str | None = None
    approval_required: bool
    approval_state: str
    execution_state: str
    requested_by: str
    approved_by: str | None = None
    approved_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    summary: str | None = None
    created_at: datetime
    updated_at: datetime


class PatchJobListResponse(BaseModel):
    items: list[PatchJobResponse]
    total: int