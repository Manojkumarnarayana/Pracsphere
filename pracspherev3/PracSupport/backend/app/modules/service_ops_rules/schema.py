from pydantic import BaseModel, ConfigDict, Field


class SavedViewUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    event_types: list[str] = Field(default_factory=list, max_length=100)
    categories: list[str] = Field(default_factory=list, max_length=100)
    service_keys: list[str] = Field(default_factory=list, max_length=100)
    active: bool = True


class EventRuleUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    event_types: list[str] = Field(default_factory=list, max_length=100)
    categories: list[str] = Field(default_factory=list, max_length=100)
    service_keys: list[str] = Field(default_factory=list, max_length=100)
    action: str = Field(pattern="^(notify|flag|escalate)$")
    recipient_key: str = Field(default="operations", max_length=300)
    active: bool = True
