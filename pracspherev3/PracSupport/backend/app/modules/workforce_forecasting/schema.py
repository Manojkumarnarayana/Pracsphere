from pydantic import BaseModel, ConfigDict, Field


class WorkforceForecastProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    interval_minutes: int = Field(default=60, ge=15, le=1440)
    target_utilization_percent: float = Field(default=75, ge=1, le=100)
    minimum_agents: int = Field(default=1, ge=0, le=10000)
    active: bool = True


class WorkforceForecastRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    profile_key: str = Field(default="STANDARD-COVERAGE", max_length=120)
    region_key: str | None = Field(default=None, max_length=120)
    horizon_hours: int = Field(default=24, ge=1, le=336)
