from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PricingCatalogUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    currency: str = Field(default="INR", max_length=10)
    active: bool = True


class PricingCatalogItemUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    sku: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    unit_price: float = Field(ge=0)
    billing_period: Literal[
        "one_time",
        "monthly",
        "quarterly",
        "annual",
    ] = "annual"
    tax_key: str | None = Field(default=None, max_length=120)
    active: bool = True


class PricingRuleUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    min_quantity: float = Field(default=0, ge=0)
    discount_percent: float = Field(default=0, ge=0, le=100)
    sku: str | None = Field(default=None, max_length=120)
    approval_threshold_percent: float = Field(default=10, ge=0, le=100)
    active: bool = True


class CommercialQuoteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str = Field(min_length=1, max_length=120)
    catalog_key: str = Field(min_length=2, max_length=120)
    contract_id: str | None = Field(default=None, max_length=120)
    validity_days: int = Field(default=30, ge=1, le=365)
    requested_discount_percent: float = Field(default=0, ge=0, le=100)
    lines: list[dict] = Field(default_factory=list)


class QuoteApprovalDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=10000)