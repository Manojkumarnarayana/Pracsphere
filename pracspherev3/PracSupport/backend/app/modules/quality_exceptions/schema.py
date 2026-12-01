from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="draft", max_length=80)
    project_key: str = Field(min_length=1, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    deliverable_key: str | None = Field(default=None, max_length=200)
    milestone_key: str | None = Field(default=None, max_length=200)
    requirement_key: str | None = Field(default=None, max_length=200)
    test_key: str | None = Field(default=None, max_length=200)
    defect_key: str | None = Field(default=None, max_length=200)
    review_key: str | None = Field(default=None, max_length=200)
    checkpoint_key: str | None = Field(default=None, max_length=200)
    uat_cycle_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    reviewer_id: str | None = Field(default=None, max_length=200)
    approver_id: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=8000)
    severity: str | None = Field(default=None, max_length=40)
    priority: str | None = Field(default=None, max_length=40)
    due_at: datetime | None = None
    review_at: datetime | None = None
    accepted_at: datetime | None = None
    exception_expires_at: datetime | None = None
    acceptance_reason: str | None = Field(default=None, max_length=4000)
    rejection_reason: str | None = Field(default=None, max_length=4000)
    exception_reason: str | None = Field(default=None, max_length=4000)
    evidence: list[str] = Field(default_factory=list)
    criteria: list[dict[str, Any]] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "accept", "waive", "request_rework", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    severity: str = Field(default="medium", max_length=40)
    justification_present: bool = False
    compensating_control_present: bool = False
    expiry_present: bool = False
    authority_present: bool = False
    evidence_count: int = Field(default=0, ge=0)
    open_related_defect_count: int = Field(default=0, ge=0)
