from pydantic import BaseModel, ConfigDict, Field


class RenewalPlaybookUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    days_before_end: int = Field(default=90, ge=1, le=730)
    health_statuses: list[str] = Field(
        default_factory=lambda: [
            "healthy",
            "watch",
            "at_risk",
        ]
    )
    actions: list[dict] = Field(default_factory=list)
    active: bool = True