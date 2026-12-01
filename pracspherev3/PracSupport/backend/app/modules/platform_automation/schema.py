from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


WorkflowStepType = Literal[
    "set_variable",
    "condition",
    "approval",
    "decision_table",
    "business_rule",
    "integration_action",
    "emit_event",
    "delay",
]


class WorkflowStep(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=250)
    step_type: WorkflowStepType
    config: dict = Field(default_factory=dict)
    on_success: str | None = Field(default=None, max_length=100)
    on_failure: str | None = Field(default=None, max_length=100)


class WorkflowDefinitionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    trigger_type: Literal[
        "manual",
        "event",
        "schedule",
    ] = "manual"
    trigger_config: dict = Field(default_factory=dict)
    steps: list[WorkflowStep] = Field(default_factory=list)
    active: bool = True


class WorkflowDefinitionResponse(BaseModel):
    id: str
    key: str
    name: str
    description: str | None = None
    trigger_type: str
    trigger_config: dict
    steps: list[WorkflowStep]
    version: int
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class WorkflowDefinitionListResponse(BaseModel):
    items: list[WorkflowDefinitionResponse]
    total: int


class WorkflowRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context: dict = Field(default_factory=dict)


class WorkflowExecutionResponse(BaseModel):
    id: str
    number: str
    workflow_key: str
    workflow_version: int
    trigger_type: str
    trigger_reference: str | None = None
    state: str
    current_step_id: str | None = None
    context: dict
    error: str | None = None
    created_by: str
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    updated_at: datetime


class WorkflowExecutionListResponse(BaseModel):
    items: list[WorkflowExecutionResponse]
    total: int


class ApprovalTemplateCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    approval_type: Literal[
        "any",
        "all",
        "minimum",
    ] = "any"
    required_approvals: int = Field(default=1, ge=1, le=100)
    approver_role_keys: list[str] = Field(default_factory=list)
    approver_user_ids: list[str] = Field(default_factory=list)
    timeout_minutes: int | None = Field(default=None, ge=1, le=10080)
    active: bool = True


class ApprovalTemplateResponse(BaseModel):
    id: str
    key: str
    name: str
    approval_type: str
    required_approvals: int
    approver_role_keys: list[str]
    approver_user_ids: list[str]
    timeout_minutes: int | None = None
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class ApprovalTaskResponse(BaseModel):
    id: str
    number: str
    template_key: str
    workflow_execution_number: str | None = None
    step_id: str | None = None
    subject: str
    description: str | None = None
    state: str
    required_approvals: int
    approver_role_keys: list[str]
    approver_user_ids: list[str]
    approvals: list[dict]
    created_at: datetime
    due_at: datetime | None = None
    completed_at: datetime | None = None
    updated_at: datetime


class ApprovalTaskListResponse(BaseModel):
    items: list[ApprovalTaskResponse]
    total: int


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=10000)


class BusinessRuleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    target: str = Field(min_length=1, max_length=200)
    when: Literal[
        "before",
        "after",
        "async",
        "manual",
    ] = "manual"
    conditions: list[dict] = Field(default_factory=list)
    actions: list[dict] = Field(default_factory=list)
    order: int = Field(default=100, ge=1, le=10000)
    active: bool = True


class DecisionTableCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    input_fields: list[str] = Field(default_factory=list)
    output_fields: list[str] = Field(default_factory=list)
    rows: list[dict] = Field(default_factory=list)
    default_output: dict = Field(default_factory=dict)
    active: bool = True


class RuleEvaluateRequest(BaseModel):
    context: dict = Field(default_factory=dict)


class ScheduledJobCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    job_type: Literal[
        "workflow",
        "event",
    ] = "workflow"
    workflow_key: str | None = Field(default=None, max_length=120)
    event_name: str | None = Field(default=None, max_length=250)
    payload: dict = Field(default_factory=dict)
    interval_minutes: int = Field(default=60, ge=1, le=525600)
    next_run_at: datetime | None = None
    active: bool = True


class ScheduledJobResponse(BaseModel):
    id: str
    key: str
    name: str
    job_type: str
    workflow_key: str | None = None
    event_name: str | None = None
    payload: dict
    interval_minutes: int
    next_run_at: datetime
    last_run_at: datetime | None = None
    last_status: str | None = None
    last_error: str | None = None
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime