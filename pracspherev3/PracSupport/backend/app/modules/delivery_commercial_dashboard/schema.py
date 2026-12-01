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
    milestone_key: str | None = Field(default=None, max_length=200)
    deliverable_key: str | None = Field(default=None, max_length=200)
    change_request_key: str | None = Field(default=None, max_length=200)
    contract_reference: str | None = Field(default=None, max_length=300)
    invoice_reference: str | None = Field(default=None, max_length=300)
    budget_reference: str | None = Field(default=None, max_length=300)
    source_system: str | None = Field(default=None, max_length=120)
    source_reference: str | None = Field(default=None, max_length=300)
    currency: str | None = Field(default=None, max_length=12)
    owner_id: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    due_at: datetime | None = None
    effective_at: datetime | None = None
    last_synced_at: datetime | None = None
    amount_reference: float | None = Field(default=None, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal["submit", "review", "approve", "reject", "acknowledge", "complete", "close", "reopen", "archive"]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    revenue_at_risk_percent: float = Field(default=0, ge=0, le=100)
    margin_risk_score: float = Field(default=0, ge=0, le=100)
    overdue_invoice_percent: float = Field(default=0, ge=0, le=100)
    effort_consumption_percent: float = Field(default=0, ge=0)
    billing_milestone_risk_percent: float = Field(default=0, ge=0, le=100)
    source_freshness_score: float = Field(default=100, ge=0, le=100)
