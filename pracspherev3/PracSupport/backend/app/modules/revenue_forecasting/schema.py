from pydantic import BaseModel, ConfigDict, Field


class RevenueForecastRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    horizon_months: int = Field(default=6, ge=1, le=36)
    currency: str = Field(default="INR", max_length=10)


class RenewalForecastRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    horizon_days: int = Field(default=180, ge=1, le=730)