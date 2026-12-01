from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RunbookStep(BaseModel):
    name: str = Field(min_length=1, max_length=250)
    command: str = Field(min_length=1, max_length=30000)
    timeout_seconds: int = Field(default=300, ge=1, le=7200)
    continue_on_error: bool = False


class RunbookCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    description: str | None = Field(default=None, max_length=30000)
    ci_keys: list[str] = Field(default_factory=list)
    steps: list[RunbookStep] = Field(min_length=1)
    approval_required: bool = True
    active: bool = True


class RunbookResponse(BaseModel):
    id: str
    key: str
    name: str
    description: str | None = None
    ci_keys: list[str]
    steps: list[RunbookStep]
    approval_required: bool
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class RunbookListResponse(BaseModel):
    items: list[RunbookResponse]
    total: int


class RemediationPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    alert_rule_keys: list[str] = Field(default_factory=list)
    severities: list[str] = Field(default_factory=list)
    ci_keys: list[str] = Field(default_factory=list)
    runbook_key: str = Field(min_length=2, max_length=100)
    auto_propose: bool = True
    approval_required: bool = True
    active: bool = True


class RemediationPolicyResponse(BaseModel):
    id: str
    key: str
    name: str
    alert_rule_keys: list[str]
    severities: list[str]
    ci_keys: list[str]
    runbook_key: str
    auto_propose: bool
    approval_required: bool
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class RemediationPolicyListResponse(BaseModel):
    items: list[RemediationPolicyResponse]
    total: int


class RemediationExecutionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    runbook_key: str = Field(min_length=2, max_length=100)
    source_type: Literal[
        "manual",
        "alert",
        "incident",
        "change",
    ] = "manual"
    source_id: str | None = Field(default=None, max_length=200)
    ci_key: str | None = Field(default=None, max_length=80)
    reason: str | None = Field(default=None, max_length=10000)


class RemediationDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=10000)


class RemediationExecutionResponse(BaseModel):
    id: str
    number: str
    runbook_key: str
    source_type: str
    source_id: str | None = None
    ci_key: str | None = None
    reason: str | None = None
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


class RemediationExecutionListResponse(BaseModel):
    items: list[RemediationExecutionResponse]
    total: int