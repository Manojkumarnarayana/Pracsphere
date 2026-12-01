from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class SubstituteCandidateInput(BaseModel):
    employee_id: str = Field(min_length=1, max_length=200)
    skills: dict[str, float] = Field(default_factory=dict)
    availability_percent: float = Field(default=0, ge=0, le=100)
    current_allocation_percent: float = Field(default=0, ge=0, le=200)


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="recommended", max_length=80)
    project_key: str | None = Field(default=None, max_length=200)
    source_employee_id: str | None = Field(default=None, max_length=200)
    recommended_employee_id: str | None = Field(default=None, max_length=200)
    recommendation_score: float = Field(default=0, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ResourceDecision(BaseModel):
    decision: Literal[
        "approve", "reject", "request_changes", "activate",
        "deactivate", "acknowledge", "recommend", "close", "archive"
    ]
    reason: str | None = Field(default=None, max_length=4000)


class EvaluationRequest(BaseModel):
    required_skills: dict[str, float] = Field(default_factory=dict)
    candidates: list[SubstituteCandidateInput] = Field(default_factory=list)
