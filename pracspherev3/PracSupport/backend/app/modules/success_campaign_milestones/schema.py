from pydantic import BaseModel, ConfigDict, Field


class CampaignMilestoneCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    execution_run_id: str = Field(min_length=1, max_length=160)
    key: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    due_at: str
    depends_on_keys: list[str] = Field(default_factory=list, max_length=100)


class CampaignMilestoneUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    milestone_id: str = Field(min_length=1, max_length=160)
    state: str = Field(pattern="^(open|in_progress|completed|blocked|cancelled)$")
    notes: str | None = Field(default=None, max_length=5000)
