from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ClientActionInput(BaseModel):
    action_key: str = Field(min_length=1, max_length=200)
    priority: str = Field(default="medium", max_length=40)
    age_days: int = Field(default=0, ge=0)
    overdue_days: int = Field(default=0, ge=0)
    blocks_delivery: bool = False


class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="open", max_length=80)
    client_key: str = Field(min_length=1, max_length=200)
    project_key: str | None = Field(default=None, max_length=200)
    owner_id: str | None = Field(default=None, max_length=200)
    due_at: str | None = None
    priority: str = Field(default="medium", max_length=40)
    blocks_delivery: bool = False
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
    actions: list[ClientActionInput] = Field(default_factory=list)
