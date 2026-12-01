from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="draft", max_length=80)
    program_key: str | None = Field(default=None, max_length=200)
    portfolio_key: str | None = Field(default=None, max_length=200)
    project_key: str | None = Field(default=None, max_length=200)
    initiative_key: str | None = Field(default=None, max_length=200)
    milestone_key: str | None = Field(default=None, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    due_at: datetime | None = None
    effective_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "acknowledge", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    total_projects: int = Field(default=0, ge=0)
    strategic_alignment_percent: float = Field(default=0, ge=0, le=100)
    at_risk_projects: int = Field(default=0, ge=0)
    blocked_projects: int = Field(default=0, ge=0)
    capacity_pressure_percent: float = Field(default=0, ge=0)
    commercial_risk_projects: int = Field(default=0, ge=0)
