from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="open", max_length=80)
    project_key: str = Field(min_length=1, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=8000)
    severity: str | None = Field(default=None, max_length=40)
    priority: str | None = Field(default=None, max_length=40)
    probability: int | None = Field(default=None, ge=1, le=5)
    impact: int | None = Field(default=None, ge=1, le=5)
    residual_probability: int | None = Field(default=None, ge=1, le=5)
    residual_impact: int | None = Field(default=None, ge=1, le=5)
    risk_key: str | None = Field(default=None, max_length=200)
    assumption_key: str | None = Field(default=None, max_length=200)
    issue_key: str | None = Field(default=None, max_length=200)
    dependency_key: str | None = Field(default=None, max_length=200)
    decision_key: str | None = Field(default=None, max_length=200)
    source_project_key: str | None = Field(default=None, max_length=200)
    target_project_key: str | None = Field(default=None, max_length=200)
    dependency_type: str | None = Field(default=None, max_length=80)
    escalation_level: str | None = Field(default=None, max_length=80)
    mitigation_strategy: str | None = Field(default=None, max_length=80)
    contingency_plan: str | None = Field(default=None, max_length=4000)
    due_at: datetime | None = None
    review_at: datetime | None = None
    accepted_by: str | None = Field(default=None, max_length=200)
    acceptance_reason: str | None = Field(default=None, max_length=4000)
    rationale: str | None = Field(default=None, max_length=4000)
    evidence: list[str] = Field(default_factory=list)
    signals: dict[str, float] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal[
        "acknowledge",
        "review",
        "recommend",
        "mitigate",
        "accept",
        "escalate",
        "resolve",
        "close",
        "reopen",
        "archive",
    ]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    critical_open_risks: int = Field(default=0, ge=0)
    high_open_risks: int = Field(default=0, ge=0)
    overdue_mitigations: int = Field(default=0, ge=0)
    critical_open_issues: int = Field(default=0, ge=0)
    escalated_issues: int = Field(default=0, ge=0)
    blocked_dependencies: int = Field(default=0, ge=0)
    overdue_dependencies: int = Field(default=0, ge=0)
    milestone_slippage_days: int = Field(default=0, ge=0)
    unvalidated_assumptions: int = Field(default=0, ge=0)
    scope_change_count: int = Field(default=0, ge=0)
    resource_pressure_percent: float = Field(default=0, ge=0, le=100)
