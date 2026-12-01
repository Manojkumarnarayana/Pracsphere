"""Schemas for the governed implementation-brief workflow.

An implementation brief is the requester's approved prompt / reference
text attached to a change request. It moves through a fixed review
route (Requester -> Agent -> BPM -> Developer -> Scrum Master); every
material edit is a new immutable version, never an overwrite.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


StageKey = Literal[
    "requester",
    "agent",
    "bpm",
    "developer",
    "scrum_master",
]

StageStatus = Literal["pending", "active", "done", "rejected"]

BriefStatus = Literal["in_review", "planned", "deferred", "rejected"]

FinalDecision = Literal[
    "ready_for_backlog",
    "ready_for_sprint",
    "deferred",
    "rejected",
]


class ReferenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=2, max_length=200)
    url: str | None = Field(default=None, max_length=2000)


class BriefCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=20)
    summary: str = Field(
        default="Initial implementation brief",
        min_length=3,
        max_length=300,
    )
    references: list[ReferenceInput] = Field(
        default_factory=list,
        max_length=10,
    )


class VersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=20)
    summary: str = Field(min_length=3, max_length=300)
    references: list[ReferenceInput] = Field(
        default_factory=list,
        max_length=10,
    )


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(min_length=2, max_length=4000)
    kind: Literal["comment", "clarification"] = "comment"
    version: int | None = Field(default=None, ge=1)


class StageDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    note: str | None = Field(default=None, max_length=2000)


class PlanDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: FinalDecision
    note: str | None = Field(default=None, max_length=2000)
    # Required for ready_for_backlog / ready_for_sprint: the Delivery
    # project the generated work item lands in (validated against the
    # real project registry, never free text).
    project_key: str | None = Field(
        default=None, min_length=2, max_length=12
    )
    # Optional for ready_for_sprint: an existing future/active sprint
    # of that project. Never guessed.
    sprint_key: str | None = Field(default=None, max_length=40)


class ReferenceAddRequest(ReferenceInput):
    pass


class StageView(BaseModel):
    key: StageKey
    label: str
    status: StageStatus
    status_label: str
    actor_id: str | None = None
    actor_name: str | None = None
    acted_at: datetime | None = None
    note: str | None = None


class ReferenceView(BaseModel):
    id: str
    label: str
    url: str | None = None
    added_by: str
    added_by_name: str
    added_at: datetime


class VersionView(BaseModel):
    version: int
    role: StageKey
    role_label: str
    author_id: str
    author_name: str
    status: Literal["current", "superseded"]
    summary: str
    content: str
    references: list[ReferenceInput]
    created_at: datetime


class EventView(BaseModel):
    id: str
    kind: str
    stage: str | None = None
    version: int | None = None
    author_id: str
    author_name: str
    author_role_label: str | None = None
    body: str | None = None
    decision: str | None = None
    created_at: datetime


class ViewerContext(BaseModel):
    """What the calling user may do right now, so the frontend can
    render only the actions the backend would accept."""

    is_requester: bool
    can_comment: bool
    can_add_reference: bool
    actionable_stage: StageKey | None = None
    can_create_version: bool
    can_decide_stage: bool
    can_plan: bool


class BriefView(BaseModel):
    number: str
    request_title: str | None = None
    requester_id: str
    requester_name: str
    status: BriefStatus
    status_label: str
    final_decision: FinalDecision | None = None
    final_decision_label: str | None = None
    active_stage: StageKey | None = None
    current_version: int
    stages: list[StageView]
    references: list[ReferenceView]
    latest: VersionView
    # Set once planning creates the engineering work item (DB07);
    # the authoritative relation stays in item_links.
    work_item_key: str | None = None
    created_at: datetime
    updated_at: datetime
    viewer: ViewerContext


class BriefSummaryView(BaseModel):
    number: str
    request_title: str | None = None
    requester_name: str
    status: BriefStatus
    status_label: str
    active_stage: StageKey | None = None
    active_stage_label: str | None = None
    current_version: int
    final_decision: FinalDecision | None = None
    final_decision_label: str | None = None
    work_item_key: str | None = None
    updated_at: datetime


class BriefListResponse(BaseModel):
    items: list[BriefSummaryView]
    total: int


class VersionListResponse(BaseModel):
    items: list[VersionView]


class EventListResponse(BaseModel):
    items: list[EventView]
