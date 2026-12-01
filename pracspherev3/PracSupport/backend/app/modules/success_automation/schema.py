from pydantic import BaseModel, ConfigDict, Field


class SuccessPlaybookUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    health_statuses: list[str] = Field(default_factory=list)
    renewal_window_days: int = Field(default=120, ge=1, le=730)
    actions: list[dict] = Field(default_factory=list)
    active: bool = True


class SuccessPlaybookRunRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str | None = Field(default=None, max_length=120)
    playbook_key: str | None = Field(default=None, max_length=120)