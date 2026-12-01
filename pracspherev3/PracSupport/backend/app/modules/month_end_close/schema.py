from pydantic import BaseModel, ConfigDict, Field


class CloseCalendarUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    close_day_offset: int = Field(default=5, ge=0, le=31)
    active: bool = True


class ClosePeriodCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    calendar_key: str = Field(min_length=2, max_length=120)
    period_start: str
    period_end: str


class CloseTaskComplete(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    notes: str | None = Field(default=None, max_length=10000)