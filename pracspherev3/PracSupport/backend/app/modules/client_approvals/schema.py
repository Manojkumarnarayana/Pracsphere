from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="pending", max_length=80)
    client_key: str = Field(min_length=1, max_length=200)
    project_key: str | None = Field(default=None, max_length=200)
    subject_key: str | None = Field(default=None, max_length=200)
    approver_id: str | None = Field(default=None, max_length=200)
    requested_at: str | None = None
    due_at: str | None = None
    decided_at: str | None = None
    approval_type: str = Field(default="delivery", max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)



class ResourceDecision(BaseModel):
    decision: Literal[
        "approve",
        "reject",
        "request_changes",
        "activate",
        "deactivate",
        "acknowledge",
        "recommend",
        "accept",
        "close",
        "archive",
    ]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    age_days: int = Field(default=0, ge=0)
    days_until_due: int
    approval_state: str = Field(default="pending", max_length=80)
    customer_impact: bool = True
    escalation_threshold_days: int = Field(default=3, ge=0)
