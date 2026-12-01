from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EntitlementCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    customer_organization_id: str | None = Field(default=None, max_length=120)
    user_id: str | None = Field(default=None, max_length=120)
    service_keys: list[str] = Field(default_factory=list)
    support_level: Literal[
        "standard",
        "priority",
        "premium",
        "critical",
    ] = "standard"
    valid_from: str | None = None
    valid_until: str | None = None
    active: bool = True


class ContractCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    number: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z0-9][A-Z0-9_.-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    customer_organization_id: str = Field(min_length=1, max_length=120)
    status: Literal[
        "draft",
        "active",
        "expired",
        "terminated",
    ] = "draft"
    start_date: str | None = None
    end_date: str | None = None
    entitlement_keys: list[str] = Field(default_factory=list)
    currency: str = Field(default="INR", max_length=10)
    annual_value: float | None = Field(default=None, ge=0)


class SubscriptionPlanCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    description: str | None = Field(default=None, max_length=10000)
    monthly_price: float = Field(default=0, ge=0)
    annual_price: float = Field(default=0, ge=0)
    currency: str = Field(default="INR", max_length=10)
    included_units: dict[str, float] = Field(default_factory=dict)
    quota_limits: dict[str, float] = Field(default_factory=dict)
    active: bool = True


class TenantSubscriptionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    plan_key: str = Field(min_length=2, max_length=120)
    billing_cycle: Literal[
        "monthly",
        "annual",
        "manual",
    ] = "monthly"
    status: Literal[
        "trial",
        "active",
        "paused",
        "cancelled",
    ] = "active"
    starts_at: str | None = None
    ends_at: str | None = None


class UsageEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    meter_key: str = Field(min_length=2, max_length=160)
    quantity: float = Field(default=1, ge=0)
    source: str | None = Field(default=None, max_length=160)
    reference: str | None = Field(default=None, max_length=500)
    metadata: dict = Field(default_factory=dict)


class UsageQuotaCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    meter_key: str = Field(min_length=2, max_length=160)
    period: Literal[
        "day",
        "month",
    ] = "month"
    limit: float = Field(gt=0)
    enforcement: Literal[
        "warn",
        "block",
    ] = "warn"
    active: bool = True