from pydantic import BaseModel, ConfigDict, Field


class HealthPolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    survey_weight: float = Field(default=0.25, ge=0, le=1)
    incident_weight: float = Field(default=0.20, ge=0, le=1)
    sla_weight: float = Field(default=0.20, ge=0, le=1)
    finance_weight: float = Field(default=0.20, ge=0, le=1)
    engagement_weight: float = Field(default=0.15, ge=0, le=1)
    healthy_threshold: float = Field(default=75, ge=0, le=100)
    at_risk_threshold: float = Field(default=50, ge=0, le=100)
    active: bool = True