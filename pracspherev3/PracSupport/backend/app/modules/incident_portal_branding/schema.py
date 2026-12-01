from pydantic import BaseModel, ConfigDict, Field


class IncidentPortalBrandProfileUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_key: str = Field(min_length=1, max_length=160)
    display_name: str = Field(min_length=1, max_length=300)
    logo_url: str | None = Field(default=None, max_length=2000)
    accent_token: str | None = Field(default=None, max_length=120)
    support_url: str | None = Field(default=None, max_length=2000)
    active: bool = True


class IncidentPortalSubscriptionUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_key: str = Field(min_length=1, max_length=160)
    recipient_key: str = Field(min_length=1, max_length=300)
    channels: list[str] = Field(default_factory=lambda: ["portal"], max_length=20)
    service_keys: list[str] = Field(default_factory=list, max_length=100)
    active: bool = True
