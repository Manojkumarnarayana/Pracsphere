from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ProjectType = Literal["software", "business", "operations"]
ProjectStatus = Literal["active", "on_hold", "completed", "archived"]

WorkItemType = Literal["epic", "story", "task", "bug", "subtask"]
# Canonical status vocabulary — the single enum every surface uses.
# in_qa / qa_failed are the DB10 verification stage. Any status can be
# set from any status (HARD RULE 3); see workflow.py.
WorkItemStatus = Literal[
    "backlog",
    "todo",
    "in_progress",
    "in_review",
    "in_qa",
    "qa_failed",
    "blocked",
    "done",
    "cancelled",
]
WorkItemPriority = Literal[
    "highest",
    "high",
    "medium",
    "low",
    "lowest",
]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=2, max_length=200)
    key: str = Field(
        min_length=2,
        max_length=12,
        pattern=r"^[A-Z][A-Z0-9]{1,11}$",
    )
    description: str | None = Field(default=None, max_length=10000)
    project_type: ProjectType = "software"
    status: ProjectStatus = "active"
    lead_user_id: str | None = None


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    project_type: ProjectType | None = None
    status: ProjectStatus | None = None
    lead_user_id: str | None = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    key: str
    description: str | None = None
    project_type: ProjectType
    status: ProjectStatus
    lead_user_id: str | None = None
    created_by: str
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int


# Structured engineering fields (DB06). Investigation captures how
# the defect shows; technical analysis captures the developer-level
# diagnosis. All optional — documents created before DB06 simply
# read as null. Deep organisational RCA stays in the Problem module.
INVESTIGATION_FIELDS = (
    "repro_steps",
    "expected_behaviour",
    "actual_behaviour",
    "environment",
)

ANALYSIS_FIELDS = (
    "suspected_component",
    "root_cause_notes",
    "workaround_notes",
    "fix_approach",
)


class WorkItemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project_key: str = Field(min_length=2, max_length=12)
    item_type: WorkItemType
    summary: str = Field(min_length=3, max_length=300)
    description: str | None = Field(default=None, max_length=20000)
    status: WorkItemStatus = "backlog"
    priority: WorkItemPriority = "medium"
    parent_key: str | None = Field(default=None, max_length=40)
    epic_key: str | None = Field(default=None, max_length=40)
    assignee_user_id: str | None = None
    reporter_user_id: str | None = None
    labels: list[str] = Field(default_factory=list)
    story_points: float | None = Field(default=None, ge=0, le=1000)
    due_date: datetime | None = None
    repro_steps: str | None = Field(default=None, max_length=20000)
    expected_behaviour: str | None = Field(default=None, max_length=20000)
    actual_behaviour: str | None = Field(default=None, max_length=20000)
    environment: str | None = Field(default=None, max_length=200)
    suspected_component: str | None = Field(default=None, max_length=300)
    root_cause_notes: str | None = Field(default=None, max_length=20000)
    workaround_notes: str | None = Field(default=None, max_length=20000)
    fix_approach: str | None = Field(default=None, max_length=20000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class WorkItemUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    summary: str | None = Field(default=None, min_length=3, max_length=300)
    description: str | None = Field(default=None, max_length=20000)
    status: WorkItemStatus | None = None
    priority: WorkItemPriority | None = None
    parent_key: str | None = Field(default=None, max_length=40)
    epic_key: str | None = Field(default=None, max_length=40)
    assignee_user_id: str | None = None
    labels: list[str] | None = None
    story_points: float | None = Field(default=None, ge=0, le=1000)
    due_date: datetime | None = None
    repro_steps: str | None = Field(default=None, max_length=20000)
    expected_behaviour: str | None = Field(default=None, max_length=20000)
    actual_behaviour: str | None = Field(default=None, max_length=20000)
    environment: str | None = Field(default=None, max_length=200)
    suspected_component: str | None = Field(default=None, max_length=300)
    root_cause_notes: str | None = Field(default=None, max_length=20000)
    workaround_notes: str | None = Field(default=None, max_length=20000)
    fix_approach: str | None = Field(default=None, max_length=20000)
    # Verification evidence recorded during QA (DB10) — the only QA
    # storage; there is deliberately no test-case subsystem.
    qa_notes: str | None = Field(default=None, max_length=20000)
    custom_fields: dict[str, Any] | None = None


class WorkItemResponse(BaseModel):
    id: str
    key: str
    project_key: str
    sequence: int
    item_type: WorkItemType
    summary: str
    description: str | None = None
    status: WorkItemStatus
    priority: WorkItemPriority
    parent_key: str | None = None
    epic_key: str | None = None
    assignee_user_id: str | None = None
    reporter_user_id: str | None = None
    labels: list[str]
    story_points: float | None = None
    due_date: datetime | None = None
    # Written by the agile module on sprint assignment/removal.
    sprint_key: str | None = None
    repro_steps: str | None = None
    expected_behaviour: str | None = None
    actual_behaviour: str | None = None
    environment: str | None = None
    suspected_component: str | None = None
    root_cause_notes: str | None = None
    workaround_notes: str | None = None
    fix_approach: str | None = None
    qa_notes: str | None = None
    custom_fields: dict[str, Any]
    created_by: str
    created_at: datetime
    updated_at: datetime


class WorkItemListResponse(BaseModel):
    items: list[WorkItemResponse]
    total: int


class ProjectMemberCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    user_id: str
    role_key: str = Field(min_length=2, max_length=100)


class ProjectMemberResponse(BaseModel):
    id: str
    project_key: str
    user_id: str
    role_key: str
    created_by: str
    created_at: datetime


class ProjectMemberListResponse(BaseModel):
    items: list[ProjectMemberResponse]
    total: int


class CommentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    body: str = Field(min_length=1, max_length=20000)


class CommentResponse(BaseModel):
    id: str
    work_item_key: str
    body: str
    author_user_id: str
    created_at: datetime
    updated_at: datetime


class CommentListResponse(BaseModel):
    items: list[CommentResponse]
    total: int


class ActivityResponse(BaseModel):
    id: str
    work_item_key: str
    action: str
    actor_user_id: str
    changes: dict[str, Any]
    metadata: dict[str, Any]
    created_at: datetime


class ActivityListResponse(BaseModel):
    items: list[ActivityResponse]
    total: int


LinkType = Literal[
    "relates_to",
    "implements",
    "fixes",
    "caused_by",
    "blocks",
]


class RecordLinkCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    work_item_key: str
    itsm_record_type: str = Field(min_length=2, max_length=50)
    itsm_record_number: str = Field(min_length=2, max_length=80)
    link_type: LinkType = "relates_to"


class RecordLinkResponse(BaseModel):
    id: str
    work_item_key: str
    itsm_record_type: str
    itsm_record_number: str
    link_type: LinkType
    created_by: str
    created_at: datetime


class RecordLinkListResponse(BaseModel):
    items: list[RecordLinkResponse]
    total: int