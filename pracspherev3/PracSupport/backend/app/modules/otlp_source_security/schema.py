from pydantic import BaseModel, ConfigDict, Field


class OtlpSourceTokenCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    profile_key: str = Field(min_length=2, max_length=120)
    source_key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    active: bool = True


class AdaptiveRateProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    profile_key: str = Field(min_length=2, max_length=120)
    source_key: str = Field(min_length=2, max_length=120)
    minimum_events_per_minute: int = Field(default=60, ge=1, le=100000)
    baseline_events_per_minute: int = Field(default=600, ge=1, le=100000)
    maximum_events_per_minute: int = Field(default=3000, ge=1, le=100000)
    adaptation_step_percent: int = Field(default=20, ge=1, le=100)
    active: bool = True
