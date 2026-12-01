from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SupervisorCommandCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    command: Literal[
        "monitor",
        "whisper",
        "barge",
        "stop_monitor",
        "stop_whisper",
        "stop_barge",
    ]
    message: str | None = Field(default=None, max_length=5000)
    target_user_id: str | None = Field(default=None, max_length=120)


class AudioEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    session_id: str = Field(min_length=1, max_length=120)
    sequence: int = Field(ge=0)
    codec: str = Field(default="opus", max_length=50)
    duration_ms: int = Field(default=20, ge=1, le=5000)
    byte_count: int = Field(default=0, ge=0)
    sidecar_state: str | None = Field(default=None, max_length=120)