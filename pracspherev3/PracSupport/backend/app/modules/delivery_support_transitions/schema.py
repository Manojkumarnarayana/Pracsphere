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
    deliverable_key: str | None = Field(default=None, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    dependency_key: str | None = Field(default=None, max_length=200)
    escalation_key: str | None = Field(default=None, max_length=200)
    closure_key: str | None = Field(default=None, max_length=200)
    acceptance_key: str | None = Field(default=None, max_length=200)
    handoff_key: str | None = Field(default=None, max_length=200)
    benefit_key: str | None = Field(default=None, max_length=200)
    review_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=12000)
    observation_text: str | None = Field(default=None, max_length=40000)
    source_refs: list[str] = Field(default_factory=list)
    rag_status: str | None = Field(default=None, max_length=20)
    severity: str | None = Field(default=None, max_length=40)
    confidence_score: float | None = Field(default=None, ge=0, le=100)
    data_freshness_percent: float | None = Field(default=None, ge=0, le=100)
    requires_human_action: bool = False
    observed_at: datetime | None = None
    due_at: datetime | None = None
    resolved_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "publish", "activate", "deactivate", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    transition_tasks_total: int = Field(default=0, ge=0)
    transition_tasks_completed: int = Field(default=0, ge=0)
    support_owner_assigned: bool = Field(default=False)
    support_process_ready: bool = Field(default=False)
    monitoring_ready_percent: float = Field(default=0, ge=0, le=100)
    open_critical_incidents: int = Field(default=0, ge=0)
