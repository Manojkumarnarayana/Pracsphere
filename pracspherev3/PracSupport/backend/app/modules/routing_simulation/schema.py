from pydantic import BaseModel, ConfigDict, Field


class RoutingSimulationPolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    skill_weight: float = Field(default=0.45, ge=0, le=1)
    capacity_weight: float = Field(default=0.30, ge=0, le=1)
    ownership_weight: float = Field(default=0.15, ge=0, le=1)
    shift_weight: float = Field(default=0.10, ge=0, le=1)
    active: bool = True


class RoutingSimulationRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    policy_key: str = Field(default="BALANCED-ROUTING", max_length=120)
    required_skills: list[str] = Field(min_length=1, max_length=50)
    service_key: str | None = Field(default=None, max_length=120)
    minimum_proficiency: int = Field(default=2, ge=1, le=5)
