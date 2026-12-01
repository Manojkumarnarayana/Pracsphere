from pydantic import BaseModel, ConfigDict, Field


class UsageBillingPolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    metric_key: str = Field(min_length=1, max_length=160)
    unit_price: float = Field(ge=0)
    included_quantity: float = Field(default=0, ge=0)
    currency: str = Field(default="INR", max_length=10)
    description: str | None = Field(default=None, max_length=500)
    active: bool = True


class UsageBillingRunRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    period_start: str
    period_end: str
    currency: str = Field(default="INR", max_length=10)