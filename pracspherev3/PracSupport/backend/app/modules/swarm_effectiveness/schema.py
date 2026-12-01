from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field

class ResourceCreate(BaseModel):
    key: str = Field(min_length=1, max_length=200)
    name: str = Field(min_length=1, max_length=300)
    state: str = Field(default="active", max_length=80)
    metadata: dict[str, Any] = Field(default_factory=dict)

class ResourceDecision(BaseModel):
    decision: Literal["approve", "reject", "request_changes", "abort", "resume", "acknowledge", "decline"]
    reason: str | None = Field(default=None, max_length=2000)

class SwarmEffectivenessRequest(BaseModel):
    # Batch 41 compatibility request model.
    model_config = ConfigDict(
        extra="allow",
    )

