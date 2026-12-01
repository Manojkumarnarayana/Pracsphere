from pydantic import BaseModel, ConfigDict, Field


class KnowledgeGapBuildRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    minimum_zero_results: int = Field(default=2, ge=1, le=100000)
    maximum_items: int = Field(default=100, ge=1, le=1000)


class KnowledgeGapActionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    backlog_item_id: str = Field(min_length=1, max_length=160)
    action: str = Field(pattern="^(assign|start_draft|resolve|dismiss)$")
    owner_user_id: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=5000)
