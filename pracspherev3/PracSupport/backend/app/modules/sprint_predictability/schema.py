from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="draft", max_length=80)
    project_key: str | None = Field(default=None, max_length=200)
    program_key: str | None = Field(default=None, max_length=200)
    portfolio_key: str | None = Field(default=None, max_length=200)
    epic_key: str | None = Field(default=None, max_length=200)
    feature_key: str | None = Field(default=None, max_length=200)
    story_key: str | None = Field(default=None, max_length=200)
    sprint_key: str | None = Field(default=None, max_length=200)
    backlog_key: str | None = Field(default=None, max_length=200)
    team_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    assignee_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    start_at: datetime | None = None
    due_at: datetime | None = None
    end_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "start", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    planned_points: float = Field(default=0, ge=0)
    completed_points: float = Field(default=0, ge=0)
    planned_items: int = Field(default=0, ge=0)
    completed_items: int = Field(default=0, ge=0)
    velocity_variance_percent: float = Field(default=0, ge=0)
    carry_forward_percent: float = Field(default=0, ge=0, le=100)
