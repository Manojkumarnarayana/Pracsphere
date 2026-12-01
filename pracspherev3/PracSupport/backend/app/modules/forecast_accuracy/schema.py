from pydantic import BaseModel, ConfigDict, Field


class ForecastAccuracyRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    forecast_snapshot_id: str = Field(min_length=1, max_length=160)


class StaffingRecommendationReview(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    recommendation_id: str = Field(min_length=1, max_length=160)
    decision: str = Field(pattern="^(approve|reject|defer)$")
    notes: str | None = Field(default=None, max_length=5000)
