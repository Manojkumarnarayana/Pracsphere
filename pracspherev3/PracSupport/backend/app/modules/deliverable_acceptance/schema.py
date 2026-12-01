from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="draft", max_length=80)
    client_key: str = Field(min_length=1, max_length=200)
    project_key: str = Field(min_length=1, max_length=200)
    deliverable_key: str = Field(min_length=1, max_length=200)
    submitted_at: str | None = None
    acceptance_due_at: str | None = None
    criteria_total: int = Field(default=0, ge=0)
    criteria_passed: int = Field(default=0, ge=0)
    qa_complete: bool = False
    evidence_complete: bool = False
    client_decision: str = Field(default="pending", max_length=80)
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
    criteria_total: int = Field(ge=0)
    criteria_passed: int = Field(ge=0)
    qa_complete: bool
    evidence_complete: bool
    open_defect_count: int = Field(default=0, ge=0)
    client_decision: str = Field(default="pending", max_length=80)
