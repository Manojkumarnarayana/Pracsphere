from pydantic import BaseModel, ConfigDict, Field


class SupportHandoffCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    from_region_key: str = Field(min_length=2, max_length=120)
    to_region_key: str | None = Field(default=None, max_length=120)
    reason: str = Field(min_length=2, max_length=5000)
    due_at: str | None = None


class SupportHandoffClaim(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    user_id: str = Field(min_length=1, max_length=120)
