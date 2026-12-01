"""Pydantic v2 request / response schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import computed_field, BaseModel, ConfigDict, Field, field_validator, model_validator

from .tax import rates as R
from .tax.engine import TaxInput
from .tax.util import valid_fy, valid_pan, valid_tan

EntityType = Literal["individual", "huf", "firm", "company"]
PAN_LETTER = {"individual": "P", "huf": "H", "firm": "F", "company": "C"}


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ------------------------------------------------------------------ auth
class LoginIn(BaseModel):
    username: str
    password: str
    # AUTH_MODE=pracauth: where PracAuth sends the browser back after MFA (forwarded only if in PRACAUTH_RETURN_ORIGINS).
    return_to: str | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    is_admin: bool
    access_level: str = "member"
    active: bool = True

    @computed_field  # type: ignore[prop-decorator]
    @property
    def can_write(self) -> bool:
        return self.access_level in ("admin", "manager", "member")


class UserCreateIn(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_.@-]+$")
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=128)
    access_level: Literal["admin", "manager", "member", "viewer"] = "member"


class UserUpdateIn(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    access_level: Optional[Literal["admin", "manager", "member", "viewer"]] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)   # admin reset


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class PresumptiveIn(BaseModel):
    fy: Optional[str] = None
    scheme: Literal["44AD", "44ADA", "44AE"]
    turnover_digital: float = Field(default=0, ge=0)      # 44AD: receipts by banking/digital modes
    turnover_other: float = Field(default=0, ge=0)        # 44AD: cash and other receipts
    gross_receipts: float = Field(default=0, ge=0)        # 44ADA
    cash_receipts_pct: Optional[float] = Field(default=None, ge=0, le=100)  # share of receipts in cash, for the higher limits
    declared_income: Optional[float] = Field(default=None, ge=0)            # if the assessee declares more than the deemed income
    heavy_vehicles: list[dict[str, float]] = []           # 44AE: [{"tons": 15, "months": 12}]
    other_vehicles: list[dict[str, float]] = []           # 44AE: [{"months": 12}]


# ------------------------------------------------------------------ clients
class ClientIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    pan: str
    entity_type: EntityType
    dob_or_incorporation: Optional[date] = None
    regime_preference: Literal["old", "new", "auto"] = "auto"
    resident: bool = True
    tan: Optional[str] = None
    is_tds_deductor: bool = False
    tds_forms: list[Literal["24Q", "26Q", "27Q"]] = []
    advance_tax_applicable: bool = True
    tax_audit_applicable: bool = False
    tp_applicable: bool = False
    has_business_income: bool = False
    email: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None
    active: bool = True

    @field_validator("pan")
    @classmethod
    def _pan(cls, v: str) -> str:
        v = v.strip().upper()
        if not valid_pan(v):
            raise ValueError("PAN must match the format AAAAA9999A (5 letters, 4 digits, 1 letter)")
        return v

    @field_validator("tan")
    @classmethod
    def _tan(cls, v: Optional[str]) -> Optional[str]:
        if v in (None, ""):
            return None
        v = v.strip().upper()
        if not valid_tan(v):
            raise ValueError("TAN must match the format AAAA99999A")
        return v

    @model_validator(mode="after")
    def _pan_matches_type(self):
        if self.pan[3] != PAN_LETTER[self.entity_type]:
            raise ValueError(f"4th character of PAN must be '{PAN_LETTER[self.entity_type]}' for a {self.entity_type}")
        return self


class ClientOut(ORM):
    id: int
    name: str
    pan: str
    entity_type: str
    dob_or_incorporation: Optional[date]
    regime_preference: str
    resident: bool
    tan: Optional[str]
    is_tds_deductor: bool
    tds_forms: list[str] = []
    advance_tax_applicable: bool
    tax_audit_applicable: bool
    tp_applicable: bool
    has_business_income: bool
    email: Optional[str]
    phone: Optional[str]
    notes: Optional[str]
    active: bool
    created_at: datetime
    party_id: Optional[str] = None
    party_name: str = ""
    party_entity_type: str = ""
    party_identifier: str = ""
    portal_visible: bool = False

    @field_validator("tds_forms", mode="before")
    @classmethod
    def _split(cls, v):
        if isinstance(v, str):
            return [x for x in v.split(",") if x]
        return v or []


# ------------------------------------------------------------------ tax computation
class ComputeIn(BaseModel):
    inputs: TaxInput
    client_id: Optional[int] = None
    use_client_profile: bool = True     # take entity type / residency / age from the client
    save: bool = False
    label: str = ""


class SavedComputationOut(ORM):
    id: int
    client_id: int
    ay: str
    label: str
    old_tax: Optional[float]
    new_tax: Optional[float]
    recommended: str
    savings: float
    created_at: datetime
    input_json: dict[str, Any]
    result_json: dict[str, Any]
    # gap1 P0-07: rate set used, verification status (banner flag) and the "final" sign-off
    rates_fy: Optional[str] = None
    rates_version: Optional[str] = None
    is_final: bool = False
    finalized_by_name: Optional[str] = None
    finalized_at: Optional[datetime] = None
    rates: Optional[dict[str, Any]] = None
    rates_stale: bool = False
    final_lock_reason: Optional[str] = None


# ------------------------------------------------------------------ TDS
class TDSCalcIn(BaseModel):
    section: str
    amount: float = Field(ge=0)
    cumulative_before: float = Field(default=0, ge=0)
    has_pan: bool = True
    payee_type: Literal["individual", "huf", "company", "firm", "other"] = "company"
    manual_tds: Optional[float] = None
    fy: Optional[str] = None            # rate set; default: the current FY

    @field_validator("fy")
    @classmethod
    def _fy(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not valid_fy(v):
            raise ValueError("fy must look like 2026-27")
        return v


class ChallanIn(BaseModel):
    client_id: int
    fy: str
    bsr_code: str = Field(pattern=r"^\d{7}$")
    serial_no: str = Field(pattern=r"^\d{1,5}$")
    challan_date: date
    amount: float = Field(gt=0)
    interest_paid: float = Field(default=0, ge=0)
    notes: Optional[str] = None

    @field_validator("fy")
    @classmethod
    def _fy(cls, v):
        if not valid_fy(v):
            raise ValueError("fy must look like 2025-26")
        return v


class ChallanOut(ORM):
    id: int
    client_id: int
    fy: str
    bsr_code: str
    serial_no: str
    challan_date: date
    amount: float
    interest_paid: float
    notes: Optional[str]
    allocated: float = 0
    balance: float = 0


class TDSEntryIn(BaseModel):
    client_id: int
    section: str
    deductee_name: str = Field(min_length=1)
    deductee_pan: Optional[str] = None
    payee_type: Literal["individual", "huf", "company", "firm", "other"] = "company"
    payment_date: date
    amount: float = Field(gt=0)
    deduction_date: Optional[date] = None      # defaults to payment_date
    tds_deducted: Optional[float] = Field(default=None, ge=0)   # defaults to the computed TDS
    challan_id: Optional[int] = None
    notes: Optional[str] = None

    @field_validator("section")
    @classmethod
    def _sec(cls, v):
        if v not in R.TDS_SECTIONS:
            raise ValueError(f"Unsupported TDS section. Supported: {', '.join(R.TDS_SECTIONS)}")
        return v

    @field_validator("deductee_pan")
    @classmethod
    def _pan(cls, v):
        if v in (None, ""):
            return None
        v = v.strip().upper()
        if not valid_pan(v):
            raise ValueError("Deductee PAN format invalid (AAAAA9999A); leave blank if PAN not available")
        return v


class TDSEntryOut(BaseModel):
    id: int
    client_id: int
    fy: str
    section: str
    deductee_name: str
    deductee_pan: Optional[str]
    payee_type: str
    payment_date: date
    amount: float
    cumulative_before: float
    rate_applied: float
    tds_computed: float
    tds_deducted: float
    deduction_date: date
    challan_id: Optional[int]
    quarter: str
    form: str
    notes: Optional[str]
    challan: Optional[dict[str, Any]] = None
    due_date: date
    deposit_date: Optional[date] = None
    flags: list[str] = []
    short_deduction: float = 0
    late_deposit_interest: float = 0
    late_deduction_interest: float = 0


class TDSReturnIn(BaseModel):
    client_id: int
    fy: str
    quarter: Literal["Q1", "Q2", "Q3", "Q4"]
    form: Literal["24Q", "26Q", "27Q"]
    status: Literal["pending", "prepared", "filed", "processed", "defective"] = "pending"
    filed_date: Optional[date] = None
    token_number: Optional[str] = None
    notes: Optional[str] = None
    certificates_issued_date: Optional[date] = None   # Form 16A (or Form 16 for 24Q Q4) issued to deductees


# ------------------------------------------------------------------ advance tax
class AdvanceTaxPlanIn(BaseModel):
    client_id: int
    fy: str
    regime: Literal["old", "new", "auto"] = "auto"
    inputs: Optional[TaxInput] = None
    tds_tcs_credit: float = Field(default=0, ge=0)
    manual_tax: Optional[float] = Field(default=None, ge=0)
    presumptive: bool = False


class AdvancePaymentIn(BaseModel):
    client_id: int
    fy: str
    kind: Literal["advance", "self_assessment"] = "advance"
    paid_date: date
    amount: float = Field(gt=0)
    bsr_code: Optional[str] = Field(default=None, pattern=r"^\d{7}$")
    serial_no: Optional[str] = Field(default=None, pattern=r"^\d{1,5}$")
    notes: Optional[str] = None


class AdvancePaymentOut(ORM):
    id: int
    client_id: int
    fy: str
    kind: str
    paid_date: date
    amount: float
    bsr_code: Optional[str]
    serial_no: Optional[str]
    notes: Optional[str]


# ------------------------------------------------------------------ ITR
ITR_STATUS = Literal["not_started", "docs_pending", "in_progress", "computed", "ready_for_filing",
                     "filed", "e_verified", "processed", "defective"]


class ITRIn(BaseModel):
    client_id: int
    ay: Optional[str] = None            # default: the current filing season (AY of the previous FY)
    form_filed: Optional[str] = None
    due_date: Optional[date] = None
    is_revised: bool = False
    original_ack_number: Optional[str] = None
    notes: Optional[str] = None
    total_income: Optional[float] = Field(default=None, ge=0)   # for the 234F fee
    tax_unpaid: Optional[float] = Field(default=None, ge=0)     # for 234A
    # optional facts used to suggest the form
    facts: Optional[dict[str, Any]] = None


class ITRUpdate(BaseModel):
    form_filed: Optional[str] = None
    due_date: Optional[date] = None
    ack_number: Optional[str] = None
    filed_date: Optional[date] = None
    original_ack_number: Optional[str] = None
    notes: Optional[str] = None
    total_income: Optional[float] = Field(default=None, ge=0)   # for the 234F fee
    tax_unpaid: Optional[float] = Field(default=None, ge=0)     # tax due at the due date after prepaid taxes (234A)


class ITRTransition(BaseModel):
    status: ITR_STATUS
    filed_date: Optional[date] = None
    ack_number: Optional[str] = None
    # Record a return already filed outside PracTax (income-tax portal, other software, an earlier year). Admins only;
    # filing date and acknowledgement are required; the maker-checker review does not apply (nothing is filed here).
    filed_outside: bool = False


class ITRFactsIn(BaseModel):
    entity_type: Literal["individual", "huf", "firm", "company", "trust", "aop", "boi"] = "individual"
    resident: bool = True
    total_income: float = 0
    has_salary_or_pension: bool = False
    house_properties: int = 0
    has_business_income: bool = False
    presumptive_only: bool = False
    ltcg_112a: float = 0
    other_capital_gains: bool = False
    agricultural_income: float = 0
    foreign_assets: bool = False
    is_director: bool = False
    unlisted_shares: bool = False
    losses_to_carry_forward: bool = False
    is_llp: bool = False
    section_11_claimed: bool = False


# ------------------------------------------------------------------ notices
NOTICE_STATUS = Literal["received", "in_progress", "replied", "closed", "appealed"]


class NoticeIn(BaseModel):
    client_id: int
    ay: Optional[str] = None
    section: str
    din: Optional[str] = None
    notice_date: Optional[date] = None
    received_date: date
    response_due_date: Optional[date] = None
    status: NOTICE_STATUS = "received"
    reply_date: Optional[date] = None
    hearing_date: Optional[date] = None
    demand_amount: Optional[float] = None
    description: Optional[str] = None
    notes: Optional[str] = None

    @field_validator("section")
    @classmethod
    def _sec(cls, v):
        if v not in R.NOTICE_SECTIONS:
            raise ValueError(f"Unsupported notice section. Supported: {', '.join(R.NOTICE_SECTIONS)}")
        return v


class NoticeOut(ORM):
    id: int
    client_id: int
    client_name: str = ""
    ay: Optional[str]
    section: str
    din: Optional[str]
    notice_date: Optional[date]
    received_date: date
    response_due_date: Optional[date]
    status: str
    reply_date: Optional[date]
    hearing_date: Optional[date] = None
    demand_amount: Optional[float]
    description: Optional[str]
    notes: Optional[str]
    overdue: bool = False
    days_left: Optional[int] = None


class CompleteIn(BaseModel):
    client_id: int
    event_key: str
    note: Optional[str] = None
    completed_on: Optional[date] = None


class PartyLinkIn(BaseModel):
    """Link a client to an existing PracHub party (PLATFORM-CONTRACTS.md, contract 1)."""
    party_id: str = Field(min_length=1, max_length=64)


class PortalVisibilityIn(BaseModel):
    portal_visible: bool
