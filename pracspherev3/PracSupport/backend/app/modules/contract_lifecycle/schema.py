from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ContractAmendmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    contract_id: str = Field(min_length=1, max_length=120)
    amendment_type: Literal[
        "price_change",
        "quantity_change",
        "term_extension",
        "scope_change",
        "coterm",
        "other",
    ]
    effective_date: str
    summary: str = Field(min_length=1, max_length=10000)
    value_delta: float = 0
    currency: str = Field(default="INR", max_length=10)
    approval_required: bool = True


class RampScheduleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    quote_id: str = Field(min_length=1, max_length=120)
    periods: list[dict] = Field(default_factory=list)


class CotermQuoteCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    customer_organization_id: str = Field(min_length=1, max_length=120)
    contract_ids: list[str] = Field(default_factory=list)
    target_end_date: str
    currency: str = Field(default="INR", max_length=10)


class ClauseUpsert(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    key: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    category: str = Field(default="general", max_length=120)
    body: str = Field(min_length=1, max_length=50000)
    jurisdiction: str | None = Field(default=None, max_length=120)
    active: bool = True


class ContractDocumentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    contract_id: str | None = Field(default=None, max_length=120)
    customer_organization_id: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=2, max_length=500)
    document_type: Literal[
        "contract",
        "amendment",
        "quote",
        "statement_of_work",
        "other",
    ] = "contract"
    source_path: str | None = Field(default=None, max_length=2000)
    clause_keys: list[str] = Field(default_factory=list)


class CommercialDocumentGenerate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source_type: Literal[
        "quote",
        "contract",
        "amendment",
    ]
    source_id: str = Field(min_length=1, max_length=120)
    title: str | None = Field(default=None, max_length=500)
    clause_keys: list[str] = Field(default_factory=list)