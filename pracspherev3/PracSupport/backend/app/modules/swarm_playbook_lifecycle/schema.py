from pydantic import BaseModel, ConfigDict, Field


class SwarmPlaybookLifecycleDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    version_id: str = Field(min_length=1, max_length=160)
    action: str = Field(pattern="^(promote|deprecate|reactivate)$")
    notes: str | None = Field(default=None, max_length=5000)
