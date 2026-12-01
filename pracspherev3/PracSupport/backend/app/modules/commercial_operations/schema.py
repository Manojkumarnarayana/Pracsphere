from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RenewalApprovalDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal[
        "approved",
        "rejected",
    ]
    notes: str | None = Field(default=None, max_length=5000)


class RenewalQuoteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    contract_number: str = Field(min_length=1, max_length=120)
    currency: str = Field(default="INR", max_length=10)
    valid_days: int = Field(default=30, ge=1, le=365)
    lines: list[dict] = Field(default_factory=list)


class TaxRuleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z][A-Z0-9_-]+$",
    )
    name: str = Field(min_length=2, max_length=300)
    rate_percent: float = Field(ge=0, le=100)
    country: str = Field(default="IN", max_length=10)
    state_code: str | None = Field(default=None, max_length=20)
    active: bool = True


class ReconciliationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    payment_intent_id: str | None = Field(default=None, max_length=120)
    invoice_number: str | None = Field(default=None, max_length=120)
    external_reference: str = Field(min_length=1, max_length=500)
    amount: float = Field(gt=0)
    currency: str = Field(default="INR", max_length=10)
    received_at: str | None = None