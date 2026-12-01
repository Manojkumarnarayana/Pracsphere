from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MigrationAttestationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    campaign_id: str = Field(min_length=1, max_length=120)
    consumer_key: str = Field(min_length=1, max_length=160)
    status: Literal[
        "not_started",
        "in_progress",
        "completed",
        "blocked",
    ]
    notes: str | None = Field(default=None, max_length=10000)


class CompatibilityWaiverCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    campaign_id: str = Field(min_length=1, max_length=120)
    consumer_key: str = Field(min_length=1, max_length=160)
    requested_until: str
    reason: str = Field(min_length=2, max_length=10000)


class ConsumerAcknowledgementCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    campaign_id: str = Field(min_length=1, max_length=120)
    consumer_key: str = Field(min_length=1, max_length=160)
    acknowledgement: Literal[
        "received",
        "planned",
        "completed",
    ]
    notes: str | None = Field(default=None, max_length=10000)