from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VoiceAdapterUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    adapter_type: Literal[
        "asterisk_ami",
        "asterisk_ari",
        "freeswitch_esl",
        "generic_webhook",
    ]
    host: str | None = Field(default=None, max_length=500)
    port: int | None = Field(default=None, ge=1, le=65535)
    username: str | None = Field(default=None, max_length=500)
    secret_env_key: str | None = Field(default=None, max_length=500)
    webhook_secret_env_key: str | None = Field(default=None, max_length=500)
    active: bool = True


class RuntimeEventIngest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    adapter_key: str = Field(min_length=2, max_length=120)
    external_call_id: str = Field(min_length=1, max_length=500)
    event_type: str = Field(min_length=1, max_length=160)
    payload: dict = Field(default_factory=dict)


class RecordingPolicyUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    record_inbound: bool = True
    record_outbound: bool = True
    consent_required: bool = True
    consent_mode: Literal[
        "announcement",
        "explicit",
        "none",
    ] = "announcement"
    retention_days: int = Field(default=90, ge=1, le=3650)
    active: bool = True


class RecordingConsentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    call_id: str = Field(min_length=1, max_length=120)
    subject: str | None = Field(default=None, max_length=500)
    decision: Literal[
        "granted",
        "denied",
    ]
    method: str = Field(default="agent_recorded", max_length=120)