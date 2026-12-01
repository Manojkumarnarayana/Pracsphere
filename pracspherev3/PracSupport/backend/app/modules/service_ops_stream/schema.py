from pydantic import BaseModel, ConfigDict, Field


class StreamEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    event_type: str = Field(min_length=2, max_length=160)
    category: str = Field(default="operations", max_length=120)
    service_key: str | None = Field(default=None, max_length=120)
    customer_key: str | None = Field(default=None, max_length=160)
    entity_type: str | None = Field(default=None, max_length=120)
    entity_id: str | None = Field(default=None, max_length=160)
    payload: dict = Field(default_factory=dict)


class OperatorPresenceUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    state: str = Field(default="active", max_length=80)
    workspace: str = Field(default="service-operations", max_length=120)
