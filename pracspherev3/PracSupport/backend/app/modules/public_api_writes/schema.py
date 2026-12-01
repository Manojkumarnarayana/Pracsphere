from pydantic import BaseModel, ConfigDict, Field


class PublicIncidentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    short_description: str = Field(min_length=2, max_length=2000)
    description: str | None = Field(default=None, max_length=100000)
    priority: str = Field(default="P4", max_length=10)
    customer_organization_id: str | None = Field(default=None, max_length=120)
    service_key: str | None = Field(default=None, max_length=120)
    caller_email: str | None = Field(default=None, max_length=500)


class PublicRequestCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    catalog_item_key: str = Field(min_length=1, max_length=120)
    short_description: str = Field(min_length=2, max_length=2000)
    customer_organization_id: str | None = Field(default=None, max_length=120)
    requested_for_user_id: str | None = Field(default=None, max_length=120)
    variables: dict = Field(default_factory=dict)


class PublicCommunicationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    record_type: str = Field(min_length=2, max_length=100)
    record_identifier: str = Field(min_length=1, max_length=160)
    message: str = Field(min_length=1, max_length=100000)
    subject: str | None = Field(default=None, max_length=1000)