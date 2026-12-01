from pydantic import BaseModel, ConfigDict, Field


class TaxProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    country: str = Field(default="IN", max_length=10)
    state_code: str | None = Field(default=None, max_length=20)
    tax_name: str = Field(default="GST", max_length=80)
    rate_percent: float = Field(default=18, ge=0, le=100)
    inclusive: bool = False
    active: bool = True


class UsageReconciliationRunRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    period_start: str
    period_end: str
    tax_profile_key: str = Field(default="INDIA-GST-18", max_length=120)