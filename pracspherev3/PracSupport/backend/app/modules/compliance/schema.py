from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


RuleOperator = Literal[
    "eq",
    "ne",
    "contains",
    "not_contains",
    "exists",
    "not_exists",
    "gte",
    "lte",
]


class ComplianceRule(BaseModel):
    field: str = Field(min_length=1, max_length=500)
    operator: RuleOperator
    expected: object | None = None
    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
    ] = "medium"
    description: str | None = Field(default=None, max_length=2000)


class ComplianceBaselineCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=250)
    platform: Literal[
        "windows",
        "linux",
        "any",
    ] = "any"
    ci_classes: list[str] = Field(default_factory=list)
    rules: list[ComplianceRule] = Field(min_length=1)
    active: bool = True


class ComplianceBaselineResponse(BaseModel):
    id: str
    key: str
    name: str
    platform: str
    ci_classes: list[str]
    rules: list[ComplianceRule]
    active: bool
    created_by: str
    created_at: datetime
    updated_at: datetime


class ComplianceBaselineListResponse(BaseModel):
    items: list[ComplianceBaselineResponse]
    total: int


class ComplianceFindingListResponse(BaseModel):
    items: list[dict]
    total: int