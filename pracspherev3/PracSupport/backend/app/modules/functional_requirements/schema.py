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
    actor: str | None = Field(default=None, max_length=300)
    business_rule_count: int = Field(default=0, ge=0)
    acceptance_criteria_count: int = Field(default=0, ge=0)
    edge_case_count: int = Field(default=0, ge=0)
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
    actor_defined: bool
    workflow_defined: bool
    business_rule_count: int = Field(default=0, ge=0)
    acceptance_criteria_count: int = Field(default=0, ge=0)
    edge_case_count: int = Field(default=0, ge=0)
    owner_present: bool
