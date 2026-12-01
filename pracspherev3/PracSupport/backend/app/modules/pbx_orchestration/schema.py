from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PbxDesiredStateCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    engine: Literal[
        "asterisk",
        "freeswitch",
    ]
    adapter_key: str = Field(min_length=2, max_length=120)
    domain: str | None = Field(default=None, max_length=500)
    extensions: list[dict] = Field(default_factory=list)
    queues: list[dict] = Field(default_factory=list)
    ivr: list[dict] = Field(default_factory=list)
    active: bool = True


class PbxApplyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    desired_state_key: str = Field(min_length=2, max_length=120)
    apply_mode: Literal[
        "render_only",
        "apply",
    ] = "render_only"


class PbxApplyDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=5000)