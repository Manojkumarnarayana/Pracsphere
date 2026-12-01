from pydantic import BaseModel, ConfigDict, Field


class SupportSkillCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    category: str | None = Field(default=None, max_length=120)
    active: bool = True


class AgentSkillUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    user_id: str = Field(min_length=1, max_length=120)
    skill_key: str = Field(min_length=2, max_length=120)
    proficiency: int = Field(ge=1, le=5)
    certified: bool = False
    active: bool = True


class ProficiencyRouteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    required_skills: list[str] = Field(min_length=1, max_length=50)
    minimum_proficiency: int = Field(default=2, ge=1, le=5)
    service_key: str | None = Field(default=None, max_length=120)
