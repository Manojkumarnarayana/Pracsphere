from pydantic import BaseModel, ConfigDict, Field


class KnowledgeCandidateCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=2, max_length=1000)
    body: str = Field(min_length=2, max_length=50000)
    category: str | None = Field(default=None, max_length=120)


class KnowledgeVersionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    article_key: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=1000)
    body: str = Field(min_length=2, max_length=50000)
    change_summary: str | None = Field(default=None, max_length=5000)


class KnowledgeReviewScheduleUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    article_key: str = Field(min_length=2, max_length=120)
    review_interval_days: int = Field(default=90, ge=1, le=3650)
    active: bool = True


class KnowledgeLifecycleTransition(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    transition: str = Field(pattern="^(supersede|retire|reactivate)$")
    notes: str | None = Field(default=None, max_length=5000)
