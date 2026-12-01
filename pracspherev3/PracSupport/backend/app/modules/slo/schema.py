from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

IndicatorType = Literal["availability", "latency", "success_rate", "custom"]

class SLOCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    key: str = Field(min_length=2, max_length=100, pattern=r"^[A-Z][A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=250)
    service_ci_key: str = Field(min_length=2, max_length=80)
    indicator_type: IndicatorType
    target_percent: float = Field(gt=0, le=100)
    window_days: int = Field(default=30, ge=1, le=365)
    latency_threshold_ms: float | None = Field(default=None, gt=0)
    active: bool = True

class SLOResponse(BaseModel):
    id: str
    key: str
    name: str
    service_ci_key: str
    indicator_type: IndicatorType
    target_percent: float
    window_days: int
    latency_threshold_ms: float | None = None
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime

class SLOListResponse(BaseModel):
    items: list[SLOResponse]
    total: int

class SLOMeasurementCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    slo_key: str
    total_events: int = Field(ge=0)
    good_events: int = Field(ge=0)
    measured_at: datetime | None = None
    metadata: dict = Field(default_factory=dict)

class SLOStatusResponse(BaseModel):
    slo_key: str
    service_ci_key: str
    target_percent: float
    actual_percent: float | None
    error_budget_percent: float
    error_budget_remaining_percent: float | None
    total_events: int
    good_events: int
    bad_events: int
    window_days: int
    status: str
