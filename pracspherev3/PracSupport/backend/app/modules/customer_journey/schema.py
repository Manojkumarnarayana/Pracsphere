from pydantic import BaseModel, ConfigDict, Field


class JourneyEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str | None = Field(default=None, max_length=120)
    user_id: str | None = Field(default=None, max_length=120)
    session_key: str | None = Field(default=None, max_length=160)
    event_type: str = Field(min_length=2, max_length=160)
    channel: str | None = Field(default=None, max_length=100)
    touchpoint: str | None = Field(default=None, max_length=160)
    related_type: str | None = Field(default=None, max_length=100)
    related_identifier: str | None = Field(default=None, max_length=160)
    properties: dict = Field(default_factory=dict)


class FunnelUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    steps: list[str] = Field(default_factory=list)
    active: bool = True