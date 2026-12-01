from pydantic import BaseModel, ConfigDict, Field


class ShiftTemplateUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    timezone: str = Field(min_length=2, max_length=120)
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=0, le=23)
    days_of_week: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4], max_length=7)
    active: bool = True


class ShiftAssignmentUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    user_id: str = Field(min_length=1, max_length=120)
    shift_key: str = Field(min_length=2, max_length=120)
    region_key: str | None = Field(default=None, max_length=120)
    active: bool = True


class AgentCapacityUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    user_id: str = Field(min_length=1, max_length=120)
    maximum_concurrency: int = Field(default=5, ge=1, le=100)
    current_workload: int = Field(default=0, ge=0, le=1000)
    available: bool = True


class WorkforceRouteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    required_skills: list[str] = Field(min_length=1, max_length=50)
    minimum_proficiency: int = Field(default=2, ge=1, le=5)
    service_key: str | None = Field(default=None, max_length=120)
