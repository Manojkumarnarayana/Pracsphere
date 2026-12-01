from pydantic import BaseModel, ConfigDict, Field


class SwarmRecommendationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    service_key: str | None = Field(default=None, max_length=120)
    required_skills: list[str] = Field(default_factory=list, max_length=50)
    maximum_members: int = Field(default=5, ge=1, le=20)
