from pydantic import BaseModel, ConfigDict, Field


class SupportSwarmCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    case_id: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=2, max_length=500)
    reason: str = Field(min_length=2, max_length=5000)


class SupportSwarmMemberAdd(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    user_id: str = Field(min_length=1, max_length=120)
    role: str = Field(default="contributor", max_length=80)