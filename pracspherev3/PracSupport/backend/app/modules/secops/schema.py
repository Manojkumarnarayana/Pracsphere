from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ThreatDetectionRuleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    data_source: Literal[
        "telemetry_logs",
        "operations_events",
        "metric_anomalies",
        "vulnerability_findings",
        "compliance_findings",
    ]
    match_field: str = Field(min_length=1, max_length=500)
    operator: Literal[
        "contains",
        "regex",
        "eq",
        "gte",
        "lte",
    ]
    value: str = Field(min_length=1, max_length=2000)
    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
    ] = "medium"
    lookback_minutes: int = Field(default=15, ge=1, le=10080)
    threshold: int = Field(default=1, ge=1, le=100000)
    auto_create_incident: bool = False
    active: bool = True


class ThreatDetectionRuleResponse(BaseModel):
    id: str
    key: str
    name: str
    data_source: str
    match_field: str
    operator: str
    value: str
    severity: str
    lookback_minutes: int
    threshold: int
    auto_create_incident: bool
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class ThreatDetectionRuleListResponse(BaseModel):
    items: list[ThreatDetectionRuleResponse]
    total: int


class ThreatFindingListResponse(BaseModel):
    items: list[dict]
    total: int


class SecurityIncidentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(min_length=3, max_length=500)
    description: str | None = Field(default=None, max_length=30000)
    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
    ] = "medium"
    threat_finding_ids: list[str] = Field(default_factory=list)
    ci_keys: list[str] = Field(default_factory=list)
    assigned_to_user_id: str | None = Field(default=None, max_length=100)


class SecurityIncidentTransition(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    state: Literal[
        "open",
        "investigating",
        "contained",
        "eradicated",
        "recovered",
        "closed",
        "cancelled",
    ]
    # False un-records the step (correction / reopening). Never locked.
    completed: bool = True
    notes: str | None = Field(default=None, max_length=10000)


class SecurityIncidentLifecycleResponse(BaseModel):
    number: str
    state: str
    steps: dict[str, dict] = Field(default_factory=dict)
    path: list[str]
    outcomes: list[str]
    done: int
    total: int
    locks: dict[str, str] = Field(default_factory=dict)
    hints: dict[str, str] = Field(default_factory=dict)


class SecurityIncidentResponse(BaseModel):
    id: str
    number: str
    title: str
    description: str | None = None
    severity: str
    state: str
    steps: dict[str, dict] | None = None
    threat_finding_ids: list[str]
    ci_keys: list[str]
    assigned_to_user_id: str | None = None
    opened_by: str
    opened_at: datetime
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class SecurityIncidentListResponse(BaseModel):
    items: list[SecurityIncidentResponse]
    total: int