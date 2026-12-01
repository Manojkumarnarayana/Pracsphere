from pydantic import BaseModel, ConfigDict, Field


class SupportCostRateUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    activity: str = Field(min_length=2, max_length=120)
    unit_cost: float = Field(ge=0)
    currency: str = Field(default="INR", max_length=10)
    active: bool = True


class ProfitabilitySnapshotRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    period_start: str
    period_end: str
    currency: str = Field(default="INR", max_length=10)