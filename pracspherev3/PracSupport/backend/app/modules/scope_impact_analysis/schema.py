from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ImpactDimensionInput(BaseModel):
    dimension: str = Field(min_length=1, max_length=100)
    score: float = Field(ge=0, le=100)
    notes: str | None = Field(default=None, max_length=2000)


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="analysis", max_length=80)
    project_key: str = Field(min_length=1, max_length=200)
    change_request_key: str | None = Field(default=None, max_length=200)
    requirement_count: int = Field(default=0, ge=0)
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
    dimensions: list[ImpactDimensionInput] = Field(default_factory=list)
