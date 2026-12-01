from pydantic import BaseModel, ConfigDict, Field


class AudienceSegmentUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    service_keys: list[str] = Field(default_factory=list, max_length=100)
    severities: list[str] = Field(default_factory=lambda: ["major", "critical"], max_length=20)
    customer_tiers: list[str] = Field(default_factory=list, max_length=50)
    active: bool = True


class AudienceMemberUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    segment_key: str = Field(min_length=2, max_length=120)
    customer_key: str = Field(min_length=1, max_length=160)
    recipient_key: str = Field(min_length=1, max_length=300)
    channel: str = Field(default="portal", max_length=80)
    active: bool = True


class CommunicationCadencePolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    severity: str = Field(default="major", max_length=80)
    interval_minutes: int = Field(default=30, ge=5, le=1440)
    template_key: str = Field(min_length=2, max_length=120)
    audience_segment_key: str | None = Field(default=None, max_length=120)
    auto_draft: bool = True
    active: bool = True


class HandoffAcknowledgeRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    handoff_id: str = Field(min_length=1, max_length=160)
    user_id: str = Field(min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=5000)
