from pydantic import BaseModel, ConfigDict, Field


class ServiceHealthEventIngest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source: str = Field(min_length=2, max_length=120)
    event_type: str = Field(min_length=2, max_length=120)
    external_event_id: str | None = Field(default=None, max_length=300)
    service_key: str = Field(min_length=2, max_length=120)
    status: str | None = Field(default=None, max_length=80)
    severity: str | None = Field(default=None, max_length=80)
    availability_percent: float | None = Field(default=None, ge=0, le=100)
    open_incidents: int | None = Field(default=None, ge=0)
    breached_slos: int | None = Field(default=None, ge=0)
    details: dict = Field(default_factory=dict)
    propagate_business_impact: bool = True
