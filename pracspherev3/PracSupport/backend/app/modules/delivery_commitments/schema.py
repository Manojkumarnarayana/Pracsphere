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
    workflow_key: str | None = Field(default=None, max_length=200)
    stage_key: str | None = Field(default=None, max_length=200)
    gate_key: str | None = Field(default=None, max_length=200)
    milestone_key: str | None = Field(default=None, max_length=200)
    commitment_key: str | None = Field(default=None, max_length=200)
    dependency_key: str | None = Field(default=None, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    rule_key: str | None = Field(default=None, max_length=200)
    version_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    start_at: datetime | None = None
    due_at: datetime | None = None
    end_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "activate", "deactivate", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    total_commitments: int = Field(default=0, ge=0)
    on_track_commitments: int = Field(default=0, ge=0)
    at_risk_commitments: int = Field(default=0, ge=0)
    breached_commitments: int = Field(default=0, ge=0)
    due_soon_commitments: int = Field(default=0, ge=0)
    customer_visible_commitments: int = Field(default=0, ge=0)
