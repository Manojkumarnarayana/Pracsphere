from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InvoiceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    number: str = Field(
        min_length=2,
        max_length=120,
        pattern=r"^[A-Z0-9][A-Z0-9_.-]+$",
    )
    customer_organization_id: str = Field(min_length=1, max_length=120)
    currency: str = Field(default="INR", max_length=10)
    subtotal: float = Field(default=0, ge=0)
    tax_amount: float = Field(default=0, ge=0)
    total_amount: float = Field(default=0, ge=0)
    due_date: str | None = None
    external_reference: str | None = Field(default=None, max_length=500)
    status: Literal[
        "draft",
        "issued",
        "paid",
        "void",
        "overdue",
    ] = "draft"


class PaymentIntentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    invoice_number: str = Field(min_length=2, max_length=120)
    amount: float = Field(gt=0)
    currency: str = Field(default="INR", max_length=10)
    provider: str = Field(default="manual", max_length=120)
    external_reference: str | None = Field(default=None, max_length=500)


class PaymentEventCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    payment_intent_id: str = Field(min_length=1, max_length=120)
    event_type: str = Field(min_length=2, max_length=160)
    provider_event_id: str | None = Field(default=None, max_length=500)
    status: Literal[
        "pending",
        "authorized",
        "captured",
        "failed",
        "refunded",
        "cancelled",
    ]
    amount: float | None = Field(default=None, ge=0)
    payload: dict = Field(default_factory=dict)