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
    milestone_key: str | None = Field(default=None, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    meeting_key: str | None = Field(default=None, max_length=200)
    risk_key: str | None = Field(default=None, max_length=200)
    issue_key: str | None = Field(default=None, max_length=200)
    requirement_key: str | None = Field(default=None, max_length=200)
    resource_key: str | None = Field(default=None, max_length=200)
    ai_run_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=12000)
    generated_text: str | None = Field(default=None, max_length=40000)
    model_provider: str | None = Field(default=None, max_length=200)
    model_name: str | None = Field(default=None, max_length=200)
    prompt_version: str | None = Field(default=None, max_length=120)
    evidence_refs: list[str] = Field(default_factory=list)
    confidence_score: float | None = Field(default=None, ge=0, le=100)
    requires_human_approval: bool = True
    start_at: datetime | None = None
    due_at: datetime | None = None
    end_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "publish", "activate", "deactivate", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    claims_total: int = Field(default=0, ge=0)
    claims_with_evidence: int = Field(default=0, ge=0)
    unsupported_claims: int = Field(default=0, ge=0)
    evidence_sources: int = Field(default=0, ge=0)
    stale_evidence_items: int = Field(default=0, ge=0)
    confidence_score: float = Field(default=0, ge=0, le=100)
