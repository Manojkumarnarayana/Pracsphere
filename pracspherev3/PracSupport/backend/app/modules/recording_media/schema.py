from pydantic import BaseModel, ConfigDict, Field


class DiarizationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    recording_id: str = Field(min_length=1, max_length=120)
    engine: str = Field(default="sidecar", max_length=120)
    expected_speakers: int | None = Field(default=None, ge=1, le=20)