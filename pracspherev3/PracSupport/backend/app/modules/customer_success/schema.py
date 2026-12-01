from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SuccessPlanCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    owner_user_id: str | None = Field(default=None, max_length=120)
    target_date: str | None = None
    status: Literal[
        "draft",
        "active",
        "at_risk",
        "completed",
        "cancelled",
    ] = "active"


class ObjectiveCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    plan_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    description: str | None = Field(default=None, max_length=10000)
    target_value: float | None = None
    current_value: float | None = None
    unit: str | None = Field(default=None, max_length=80)
    due_date: str | None = None


class MilestoneCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    plan_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    due_date: str | None = None


class RiskCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str = Field(min_length=1, max_length=120)
    plan_id: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    severity: Literal[
        "low",
        "medium",
        "high",
        "critical",
    ] = "medium"
    mitigation: str | None = Field(default=None, max_length=10000)


class UsageEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str = Field(min_length=1, max_length=120)
    product_key: str = Field(min_length=1, max_length=120)
    feature_key: str = Field(min_length=1, max_length=160)
    event_type: str = Field(min_length=1, max_length=160)
    quantity: float = Field(default=1, ge=0)
    user_identifier: str | None = Field(default=None, max_length=300)
    occurred_at: str | None = None
    properties: dict = Field(default_factory=dict)