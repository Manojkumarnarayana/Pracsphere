from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ExclusionInput(BaseModel):
    exclusion_key: str = Field(min_length=1, max_length=200)
    reason_present: bool = True
    customer_visible: bool = True
    owner_present: bool = True
    acknowledged: bool = False


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="active", max_length=80)
    project_key: str = Field(min_length=1, max_length=200)
    client_key: str | None = Field(default=None, max_length=200)
    reason: str | None = Field(default=None, max_length=4000)
    owner_id: str | None = Field(default=None, max_length=200)
    customer_visible: bool = True
    client_acknowledged: bool = False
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
    exclusions: list[ExclusionInput] = Field(default_factory=list)
