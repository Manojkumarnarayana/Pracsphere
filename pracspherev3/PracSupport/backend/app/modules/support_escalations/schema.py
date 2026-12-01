from pydantic import BaseModel, ConfigDict, Field


class SupportEscalationPolicyCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    trigger_after_minutes: int = Field(ge=1, le=43200)
    priority: str | None = Field(default=None, max_length=80)
    customer_tier: str | None = Field(default=None, max_length=80)
    target_group_key: str = Field(min_length=2, max_length=120)
    active: bool = True