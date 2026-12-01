from pydantic import BaseModel, ConfigDict, Field


class RetentionSnapshotRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    cohort_months: int = Field(default=12, ge=1, le=60)
    currency: str = Field(default="INR", max_length=10)