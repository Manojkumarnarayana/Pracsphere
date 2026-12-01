from pydantic import BaseModel, ConfigDict, Field


class EbrMetricPackUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    metrics: list[str] = Field(min_length=1, max_length=100)
    active: bool = True


class EbrMetricCaptureRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_key: str = Field(min_length=1, max_length=160)
    metric_pack_key: str = Field(min_length=2, max_length=120)
    period_label: str = Field(min_length=2, max_length=120)


class SuccessPlaybookUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    maximum_health_score: float = Field(default=60, ge=0, le=100)
    actions: list[str] = Field(min_length=1, max_length=100)
    active: bool = True


class CustomerHealthFusionProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    adoption_weight: float = Field(default=0.30, ge=0, le=1)
    support_weight: float = Field(default=0.30, ge=0, le=1)
    sentiment_weight: float = Field(default=0.20, ge=0, le=1)
    renewal_weight: float = Field(default=0.20, ge=0, le=1)
    active: bool = True


class CustomerHealthFusionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_key: str = Field(min_length=1, max_length=160)
    profile_key: str = Field(default="STANDARD-CUSTOMER-HEALTH", max_length=120)
    adoption_score: float | None = Field(default=None, ge=0, le=100)
    support_risk_score: float | None = Field(default=None, ge=0, le=100)
    sentiment_score: float | None = Field(default=None, ge=0, le=100)
    renewal_risk_score: float | None = Field(default=None, ge=0, le=100)


class SuccessPlaybookSuggestionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_key: str = Field(min_length=1, max_length=160)
