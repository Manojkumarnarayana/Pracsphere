from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="draft", max_length=80)
    project_key: str = Field(min_length=1, max_length=200)
    parent_requirement_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    architecture_area: str | None = Field(default=None, max_length=300)
    nonfunctional_category: str | None = Field(default=None, max_length=120)
    measurable_target_count: int = Field(default=0, ge=0)
    dependency_count: int = Field(default=0, ge=0)
    approved: bool = False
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
    architecture_area_defined: bool
    measurable_target_count: int = Field(default=0, ge=0)
    dependency_count: int = Field(default=0, ge=0)
    security_reviewed: bool = False
    operability_reviewed: bool = False
    owner_present: bool
