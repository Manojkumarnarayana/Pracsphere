from pydantic import BaseModel, ConfigDict, Field


class CustomerSuccessSegmentUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    maximum_health_score: float | None = Field(default=None, ge=0, le=100)
    minimum_churn_score: float | None = Field(default=None, ge=0, le=100)
    minimum_expansion_score: float | None = Field(default=None, ge=0, le=100)
    active: bool = True


class CustomerSuccessCampaignUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    segment_key: str = Field(min_length=2, max_length=120)
    playbook_key: str = Field(min_length=2, max_length=120)
    active: bool = True


class CampaignBuildRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    campaign_key: str = Field(min_length=2, max_length=120)
