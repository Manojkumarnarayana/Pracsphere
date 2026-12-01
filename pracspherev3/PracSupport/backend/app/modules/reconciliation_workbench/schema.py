from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReconciliationAccountUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=300)
    account_type: Literal["bank", "balance_sheet"]
    ledger_account: str = Field(min_length=1, max_length=300)
    currency: str = Field(default="INR", max_length=10)
    active: bool = True


class ReconciliationItemCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    account_key: str = Field(min_length=2, max_length=120)
    period_end: str
    book_balance: float
    external_balance: float
    description: str | None = Field(default=None, max_length=2000)


class ReconciliationResolution(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    status: Literal["matched", "explained", "adjustment_required"]
    notes: str | None = Field(default=None, max_length=10000)
    evidence_reference: str | None = Field(default=None, max_length=2000)