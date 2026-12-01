"""PracExpenses API (spec/04-API-SURFACE.md). Levels: viewer reads, member records own expenses, manager approves / refuses /
posts / pays (never their own), admin configures. Rules are in services/expenses.py."""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import date, time
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, File, Header, Query, Request, Response, UploadFile
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit
from ..auth import admin, manager, member, viewer
from ..config import get_settings
from ..database import get_db, utcnow
from ..deps import fail, tenant_of
from ..models import CashEntry, Expense, ExpenseAttendee, ExpenseCategory, ExpenseDimension, ExpenseEmployee, ReceiptFile, User
from ..schemas_common import APIModel
from ..service_auth import ServiceCaller, require_service
from ..services import categories as cat_svc
from ..services import expenses as svc
from ..services import finance

router = APIRouter(tags=["expenses"])
Unit = Literal["unit", "km", "day", "night"]
Mode = Literal["own_account", "company_account"]


# ------------------------------------------------------------------ schemas
class CategoryIn(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    hint: str = Field(default="", max_length=1000)
    unit: Unit = "unit"
    default_unit_cost: Decimal = Field(default=Decimal("0"), ge=0)
    default_tax_rate: Decimal = Field(default=Decimal("0"), ge=0, lt=100)
    ledger: str = Field(default="", max_length=160)
    itc: bool = False
    limit_amount: Decimal | None = Field(default=None, gt=0)
    active: bool = True
    parent_id: uuid.UUID | None = None  # empty: a top-level category; three levels at most
    ask_attendees: bool = False  # the expense records the people present (meals): each one's share is their benefit
    recoverable: bool = False  # usually billed on to the client: new expenses start as billable

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        return v.strip().upper()


class CategoryOut(APIModel):
    id: uuid.UUID
    code: str
    name: str
    hint: str
    unit: str
    default_unit_cost: Decimal
    default_tax_rate: Decimal
    ledger: str
    itc: bool
    limit_amount: Decimal | None
    active: bool
    parent_id: uuid.UUID | None
    system: bool
    ask_attendees: bool
    recoverable: bool
    level: int = 1
    path: str = ""
    ledger_effective: str = ""  # its own ledger, else its nearest parent's
    usable: bool = True  # it and every parent are active
    child_count: int = 0  # not "children": antd tables read that as nested rows
    parent_code: str = ""  # so a JSON export keeps its tree in another firm


DimKind = Literal["cost_center", "profit_center"]


class DimensionIn(BaseModel):
    kind: DimKind
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    active: bool = True

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        return v.strip().upper()


class DimensionOut(APIModel):
    id: uuid.UUID
    kind: str
    code: str
    name: str
    active: bool
    used: int = 0  # expenses allocated to it (they keep it when it is archived)


class AttendeeIn(BaseModel):
    employee_id: uuid.UUID | None = None
    name: str = Field(default="", max_length=160)  # a guest (no employee)


class AttendeeOut(BaseModel):
    employee_id: uuid.UUID | None
    name: str
    share: Decimal


class EmployeeIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    code: str = Field(default="", max_length=40)
    department: str = Field(default="", max_length=120)
    user_id: uuid.UUID | None = None
    approver_user_id: uuid.UUID | None = None
    active: bool = True


class EmployeeOut(APIModel):
    id: uuid.UUID
    name: str
    code: str
    department: str
    user_id: uuid.UUID | None
    approver_user_id: uuid.UUID | None
    active: bool


class SettingsIn(BaseModel):
    finance_entity: str = Field(default="", max_length=200)
    payable_ledger: str = Field(default="", max_length=160)
    card_ledger: str = Field(default="", max_length=160)
    input_gst_ledger: str = Field(default="", max_length=160)
    gst_registered: bool = False  # off: no GST is split out of expenses or cash entries; category rates are kept
    gstin: str = Field(default="", max_length=15)

    @field_validator("gstin")
    @classmethod
    def _gstin(cls, v: str) -> str:
        v = v.strip().upper()
        if v and not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", v):
            raise ValueError("GSTIN is 15 characters: state code, PAN, entity number, Z, check character")
        return v


class SettingsOut(SettingsIn):
    finance_linked: bool = False


class PersonOut(BaseModel):
    id: uuid.UUID
    display_name: str
    email: str
    level: str
    last_seen_at: object | None = None  # last time they opened PracExpenses


class PeopleOut(BaseModel):
    me: PersonOut
    my_employee_id: uuid.UUID | None
    users: list[PersonOut]


class ReceiptOut(APIModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size: int
    sha256: str
    used_on: list[str] = []


class ExpenseIn(BaseModel):
    title: str = Field(default="", max_length=255)
    employee_id: uuid.UUID
    category_id: uuid.UUID
    expense_date: date
    expense_time: time | None = None  # left out of the body: kept as it is on an edit
    quantity: Decimal = Field(default=Decimal("1"), gt=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    total: Decimal | None = Field(default=None, ge=0)
    tax_rate: Decimal | None = Field(default=None, ge=0, lt=100)
    payment_mode: Mode = "own_account"
    vendor: str = Field(default="", max_length=200)
    bill_reference: str = Field(default="", max_length=120)
    receipt_id: uuid.UUID | None = None
    notes: str = Field(default="", max_length=4000)
    # Left out of the body (the expense sheet sends none of these): kept as they are on an edit.
    attendees: list[AttendeeIn] | None = Field(default=None, max_length=50)
    cost_center_id: uuid.UUID | None = None
    profit_center_id: uuid.UUID | None = None
    work_order: str = Field(default="", max_length=80)
    client_name: str = Field(default="", max_length=200)
    billable: bool = False


class ExpenseOut(APIModel):
    id: uuid.UUID
    number: str
    title: str
    employee_id: uuid.UUID
    employee_name: str = ""
    category_id: uuid.UUID
    category_name: str = ""
    expense_date: date
    expense_time: time | None = None
    quantity: Decimal
    unit_cost: Decimal | None
    total: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    payment_mode: str
    vendor: str
    bill_reference: str
    receipt_id: uuid.UUID | None
    receipt_name: str = ""
    notes: str
    status: str
    policy_flags: list[str] = []
    policy_disposition: str

    @field_validator("policy_flags", mode="before")
    @classmethod
    def _flags(cls, v):  # stored comma separated
        return [f for f in v.split(",") if f] if isinstance(v, str) else v
    created_by_user_id: uuid.UUID | None
    approver_user_id: uuid.UUID | None
    approver_name: str = ""
    submitted_at: object | None
    approved_by_name: str = ""
    approved_at: object | None
    refused_reason: str
    refused_by_name: str = ""
    refused_at: object | None
    returned_reason: str = ""
    returned_by_name: str = ""
    returned_at: object | None = None
    split_from_id: uuid.UUID | None
    finance_ref: str
    finance_status: str
    sent_at: object | None
    paid_on: date | None
    paid_via: str
    paid_reference: str
    cost_center_id: uuid.UUID | None = None
    cost_center_name: str = ""
    profit_center_id: uuid.UUID | None = None
    profit_center_name: str = ""
    work_order: str = ""
    client_name: str = ""
    billable: bool = False
    attendees: list[AttendeeOut] = []
    category_path: str = ""
    created_at: object
    mine: bool = False
    can_check: bool = False  # manager and not the maker (kept for older screens)
    can_approve: bool = False  # submitted and this person decides it: its assigned approver (or admin), else any manager; never the maker
    can_pay: bool = False  # waiting reimbursement and this person records the payment (manager, not the maker)
    waiting_reimbursement: bool = False  # employee-paid, approved or posted (the one definition every screen uses)


class DispositionIn(BaseModel):
    disposition: str = Field(default="", max_length=1000)


class RefuseIn(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class SplitPart(BaseModel):
    total: Decimal = Field(gt=0)
    title: str = Field(default="", max_length=255)
    category_id: uuid.UUID | None = None
    employee_id: uuid.UUID | None = None
    tax_rate: Decimal | None = Field(default=None, ge=0, lt=100)


class SplitIn(BaseModel):
    parts: list[SplitPart] = Field(min_length=2, max_length=20)


class PayIn(BaseModel):
    paid_on: date
    paid_via: Literal["bank", "cash", "salary", "other"] = "bank"
    reference: str = Field(default="", max_length=120)
    cash_book_id: uuid.UUID | None = None  # paid by cash from this petty cash book: the cash out is written there


class FinancePaidIn(BaseModel):
    finance_ref: str = Field(default="", max_length=80)
    amount: Decimal
    paid_on: date
    reference: str = Field(default="", max_length=120)


# ------------------------------------------------------------------ helpers
def _names(db: Session, ids: set) -> dict:
    ids = {i for i in ids if i}
    return {u.id: (u.display_name or u.email) for u in db.scalars(select(User).where(User.id.in_(ids))).all()} if ids else {}


def out_many(db: Session, user: User, rows: list[Expense]) -> list[dict]:
    emps = {e.id: e for e in db.scalars(select(ExpenseEmployee).where(ExpenseEmployee.id.in_({r.employee_id for r in rows}))).all()} if rows else {}
    tree = cat_svc.tree_of(db, rows[0].tenant_id) if rows else None
    cats = {c.id: c.name for c in tree.by_id.values()} if tree else {}
    dims = {d.id: f"{d.code} {d.name}" for d in db.scalars(select(ExpenseDimension).where(ExpenseDimension.id.in_(
        {r.cost_center_id for r in rows if r.cost_center_id} | {r.profit_center_id for r in rows if r.profit_center_id}))).all()} if rows else {}
    people: dict = {}
    if rows:
        for a in db.scalars(select(ExpenseAttendee).where(ExpenseAttendee.expense_id.in_({r.id for r in rows})).order_by(ExpenseAttendee.position)).all():
            people.setdefault(a.expense_id, []).append({"employee_id": a.employee_id, "name": a.name, "share": a.share})
    files = {f.id: f.filename for f in db.execute(select(ReceiptFile.id, ReceiptFile.filename).where(ReceiptFile.id.in_({r.receipt_id for r in rows if r.receipt_id})))} if rows else {}
    names = _names(db, {r.approver_user_id for r in rows} | {r.approved_by_user_id for r in rows} | {r.refused_by_user_id for r in rows}
                   | {r.returned_by_user_id for r in rows})
    manager = svc.is_manager(user)
    out = []
    for r in rows:
        emp = emps.get(r.employee_id)
        mine = r.created_by_user_id == user.id or bool(emp and emp.user_id == user.id)
        d = ExpenseOut.model_validate(r).model_dump(mode="json")
        d.update(employee_name=emp.name if emp else "", category_name=cats.get(r.category_id, ""), receipt_name=files.get(r.receipt_id, ""),
                 policy_flags=[f for f in r.policy_flags.split(",") if f], approver_name=names.get(r.approver_user_id, ""),
                 approved_by_name=names.get(r.approved_by_user_id, ""), refused_by_name=names.get(r.refused_by_user_id, ""),
                 mine=mine, can_check=manager and not mine, returned_by_name=names.get(r.returned_by_user_id, ""),
                 can_approve=r.status == "submitted" and user.level != "viewer" and svc.approver_ok(user, r) and not mine,
                 can_pay=manager and not mine and svc.waiting_reimbursement(r) and r.status == "approved",
                 waiting_reimbursement=svc.waiting_reimbursement(r), cost_center_name=dims.get(r.cost_center_id, ""), profit_center_name=dims.get(r.profit_center_id, ""),
                 attendees=[AttendeeOut(**a).model_dump(mode="json") for a in people.get(r.id, [])],
                 category_path=tree.path(tree.by_id[r.category_id]) if tree and r.category_id in tree.by_id else "")
        out.append(d)
    return out


def out_one(db: Session, user: User, e: Expense) -> dict:
    return out_many(db, user, [e])[0]


def _commit(db: Session, user: User, e: Expense) -> dict:
    db.commit()
    db.refresh(e)
    return out_one(db, user, e)


# ------------------------------------------------------------------ people and settings
@router.get("/people", response_model=PeopleOut)
def people(user: User = Depends(viewer), db: Session = Depends(get_db)):
    """The signed-in person, their employee record, and the firm's users who have opened PracExpenses (approver pick list)."""
    tenant = tenant_of(user)
    users = db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.display_name)).all()
    users = [u for u in users if (u.tenant_id or tenant) == tenant]
    emp = svc.my_employee(db, user)
    p = lambda u: PersonOut(id=u.id, display_name=u.display_name or u.email, email=u.email, level=u.level, last_seen_at=u.last_seen_at)  # noqa: E731
    return PeopleOut(me=p(user), my_employee_id=emp.id if emp else None, users=[p(u) for u in users])


@router.get("/settings", response_model=SettingsOut)
def settings_get(user: User = Depends(viewer), db: Session = Depends(get_db)):
    st = svc.settings_of(db, tenant_of(user))
    db.commit()
    return SettingsOut(finance_entity=st.finance_entity, payable_ledger=st.payable_ledger, card_ledger=st.card_ledger,
                       input_gst_ledger=st.input_gst_ledger, gst_registered=st.gst_registered, gstin=st.gstin, finance_linked=finance.configured())


@router.put("/settings", response_model=SettingsOut)
def settings_put(body: SettingsIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    st = svc.settings_of(db, tenant_of(user))
    was = st.gst_registered
    for k, v in body.model_dump(exclude_unset=True).items():  # what is not sent stays as it is
        setattr(st, k, v.strip() if isinstance(v, str) else v)
    st.updated_at = utcnow()
    summary = "PracExpenses settings changed"
    if was != st.gst_registered:
        summary += "; firm " + ("registered under GST: GST is split out of new expenses" if st.gst_registered else "not registered under GST: no GST is split out")
    audit.record(db, actor=user, action="settings.updated", entity_type="expense_settings", summary=summary, request=request)
    db.commit()
    return settings_get(user, db)


# ------------------------------------------------------------------ categories
def _cat_out(tree: cat_svc.Tree, c: ExpenseCategory) -> dict:
    d = CategoryOut.model_validate(c).model_dump(mode="json")
    parent = tree.by_id.get(c.parent_id) if c.parent_id else None
    d.update(level=tree.level(c), path=tree.path(c), ledger_effective=tree.ledger(c), usable=tree.usable(c), child_count=len(tree.kids.get(c.id, [])),
             parent_code=parent.code if parent else "")
    return d


@router.get("/categories", response_model=list[CategoryOut])
def categories(user: User = Depends(viewer), db: Session = Depends(get_db)):
    """The firm's categories, parents before their children (the system set for a CA office is written the first time)."""
    tenant = tenant_of(user)
    if cat_svc.ensure_system_safely(db, tenant):
        db.commit()
    tree = cat_svc.tree_of(db, tenant)
    return [_cat_out(tree, c) for c in tree.ordered()]


class StandardOut(BaseModel):
    added: int
    total: int


@router.post("/categories/standard", response_model=StandardOut)
def categories_standard(request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Admin: add the standard (system) categories the firm lacks. Safe to run again: what is there is left as it is, nothing is
    duplicated, and a firm's own category with a system code becomes that system category with its own values."""
    tenant = tenant_of(user)
    n = cat_svc.ensure_system_safely(db, tenant)
    audit.record(db, actor=user, action="category.standard_added", entity_type="expense_category", request=request,
                 summary=f"Standard categories: {n} added" if n else "Standard categories: all there already")
    db.commit()
    return StandardOut(added=n, total=len(cat_svc.tree_of(db, tenant).by_id))


def _unique_code(db: Session, tenant: str, code: str, not_id=None) -> None:
    q = select(ExpenseCategory.id).where(ExpenseCategory.tenant_id == tenant, ExpenseCategory.code == code)
    if not_id:
        q = q.where(ExpenseCategory.id != not_id)
    if db.scalar(q) or (not_id is None and code in cat_svc.SYSTEM_CODES):
        raise fail(409, "duplicate_code", f"Category code {code} is already used")


def _one(db: Session, c: ExpenseCategory) -> dict:
    tree = cat_svc.tree_of(db, c.tenant_id)
    return _cat_out(tree, tree.by_id[c.id])


@router.post("/categories", response_model=CategoryOut, status_code=201)
def category_create(body: CategoryIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    tenant = tenant_of(user)
    cat_svc.ensure_system(db, tenant)
    _unique_code(db, tenant, body.code)
    cat_svc.check_parent(db, tenant, None, body.parent_id)
    c = ExpenseCategory(tenant_id=tenant, system=False, **body.model_dump())
    db.add(c)
    db.flush()
    audit.record(db, actor=user, action="category.created", entity_type="expense_category", entity_id=str(c.id), label=c.name, request=request)
    db.commit()
    return _one(db, c)


@router.patch("/categories/{cid}", response_model=CategoryOut)
def category_update(cid: str, body: CategoryIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    """Edit a category. A system category keeps its code and parent (the rest may change, and it may be archived)."""
    c = svc.get_category(db, tenant_of(user), cid)
    if c.system and (body.code != c.code or body.parent_id != c.parent_id):
        raise fail(409, "system_category", f"{c.name} is a system category: its reference and parent stay as they are")
    _unique_code(db, c.tenant_id, body.code, c.id)
    cat_svc.check_parent(db, c.tenant_id, c, body.parent_id)
    for k, v in body.model_dump().items():
        setattr(c, k, v)
    audit.record(db, actor=user, action="category.updated", entity_type="expense_category", entity_id=str(c.id), label=c.name, request=request)
    db.commit()
    return _one(db, c)


# ------------------------------------------------------------------ cost and profit centres
@router.get("/dimensions", response_model=list[DimensionOut])
def dimensions(kind: DimKind | None = Query(default=None), user: User = Depends(viewer), db: Session = Depends(get_db)):
    """Cost and profit centres, each with how many expenses are allocated to it. Archiving one keeps those allocations."""
    from sqlalchemy import func
    tenant = tenant_of(user)
    q = select(ExpenseDimension).where(ExpenseDimension.tenant_id == tenant)
    if kind:
        q = q.where(ExpenseDimension.kind == kind)
    used: dict = {}
    for col in (Expense.cost_center_id, Expense.profit_center_id):
        for did, n in db.execute(select(col, func.count()).where(Expense.tenant_id == tenant, col.is_not(None)).group_by(col)).all():
            used[did] = used.get(did, 0) + n
    return [DimensionOut.model_validate(d).model_copy(update={"used": used.get(d.id, 0)}) for d in db.scalars(q.order_by(ExpenseDimension.kind, ExpenseDimension.code)).all()]


def _unique_dim(db: Session, tenant: str, body: DimensionIn, not_id=None) -> None:
    q = select(ExpenseDimension.id).where(ExpenseDimension.tenant_id == tenant, ExpenseDimension.kind == body.kind, ExpenseDimension.code == body.code)
    if not_id:
        q = q.where(ExpenseDimension.id != not_id)
    if db.scalar(q):
        raise fail(409, "duplicate_code", f"Code {body.code} is already used")


@router.post("/dimensions", response_model=DimensionOut, status_code=201)
def dimension_create(body: DimensionIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    tenant = tenant_of(user)
    _unique_dim(db, tenant, body)
    d = ExpenseDimension(tenant_id=tenant, **body.model_dump())
    db.add(d)
    db.flush()
    audit.record(db, actor=user, action=f"{body.kind}.created", entity_type="expense_dimension", entity_id=str(d.id), label=f"{d.code} {d.name}", request=request)
    db.commit()
    return d


@router.patch("/dimensions/{did}", response_model=DimensionOut)
def dimension_update(did: str, body: DimensionIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    tenant = tenant_of(user)
    d = svc.get_dimension(db, tenant, did, body.kind)
    _unique_dim(db, tenant, body, d.id)
    d.code, d.name, d.active = body.code, body.name.strip(), body.active
    audit.record(db, actor=user, action=f"{body.kind}.updated", entity_type="expense_dimension", entity_id=str(d.id), label=f"{d.code} {d.name}", request=request)
    db.commit()
    return d


# ------------------------------------------------------------------ benefits
class BenefitCat(BaseModel):
    category: str
    amount: Decimal


class BenefitRow(BaseModel):
    employee_id: uuid.UUID
    name: str
    code: str
    department: str
    count: int
    amount: Decimal
    by_category: list[BenefitCat]


class BenefitsOut(BaseModel):
    rows: list[BenefitRow]
    guests: dict


@router.get("/reports/benefits", response_model=BenefitsOut)
def benefits_report(date_from: date | None = Query(default=None, alias="from"), date_to: date | None = Query(default=None, alias="to"),
                    user: User = Depends(manager), db: Session = Depends(get_db)):
    """Benefits by person: each employee's share of the meals (and other people-present expenses) they were at, once approved."""
    return svc.benefits(db, tenant_of(user), date_from, date_to)


class MealPerson(BaseModel):
    name: str
    employee_id: uuid.UUID | None
    share: Decimal


class MealRow(BaseModel):
    id: uuid.UUID
    number: str
    title: str
    expense_date: date
    category_path: str
    status: str
    total: Decimal
    people: int
    share: Decimal  # this employee's share (their benefit from this meal)
    guest_share: Decimal  # what the guests' places came to
    attendees: list[MealPerson]
    cost_center_name: str = ""
    profit_center_name: str = ""
    client_name: str = ""


@router.get("/reports/benefits/{employee_id}/meals", response_model=list[MealRow])
def benefit_meals(employee_id: str, date_from: date | None = Query(default=None, alias="from"), date_to: date | None = Query(default=None, alias="to"),
                  user: User = Depends(manager), db: Session = Depends(get_db)):
    """The approved meal records behind one employee's benefit: each expense they were present at, everyone present, the guests'
    share and the allocation of each person per meal. The shares add up to the Benefits by Person total for the same period."""
    emp = svc.get_employee(db, tenant_of(user), employee_id)
    ids = select(ExpenseAttendee.expense_id).where(ExpenseAttendee.employee_id == emp.id)
    q = select(Expense).where(Expense.tenant_id == emp.tenant_id, Expense.id.in_(ids), Expense.status.in_(svc.BENEFIT_STATUSES))
    if date_from:
        q = q.where(Expense.expense_date >= date_from)
    if date_to:
        q = q.where(Expense.expense_date <= date_to)
    rows = list(db.scalars(q.order_by(Expense.expense_date, Expense.number)).all())
    if not rows:
        return []
    people: dict = {}
    for a in db.scalars(select(ExpenseAttendee).where(ExpenseAttendee.expense_id.in_([r.id for r in rows])).order_by(ExpenseAttendee.position)).all():
        people.setdefault(a.expense_id, []).append(a)
    tree = cat_svc.tree_of(db, emp.tenant_id)
    dims = {d.id: f"{d.code} {d.name}" for d in db.scalars(select(ExpenseDimension).where(ExpenseDimension.tenant_id == emp.tenant_id)).all()}
    out = []
    for r in rows:
        ps = people.get(r.id, [])
        out.append(MealRow(id=r.id, number=r.number, title=r.title, expense_date=r.expense_date, status=r.status, total=r.total, people=len(ps),
                           category_path=tree.path(tree.by_id[r.category_id]) if r.category_id in tree.by_id else "",
                           share=sum((a.share for a in ps if a.employee_id == emp.id), Decimal("0")),
                           guest_share=sum((a.share for a in ps if a.employee_id is None), Decimal("0")),
                           attendees=[MealPerson(name=a.name, employee_id=a.employee_id, share=a.share) for a in ps],
                           cost_center_name=dims.get(r.cost_center_id, ""), profit_center_name=dims.get(r.profit_center_id, ""), client_name=r.client_name))
    return out


# ------------------------------------------------------------------ employees
@router.get("/employees", response_model=list[EmployeeOut])
def employees(user: User = Depends(viewer), db: Session = Depends(get_db)):
    return db.scalars(select(ExpenseEmployee).where(ExpenseEmployee.tenant_id == tenant_of(user)).order_by(ExpenseEmployee.name)).all()


def _check_people(db: Session, tenant: str, body: EmployeeIn, not_id=None) -> None:
    svc.tenant_user(db, tenant, body.user_id, "Signs in as")
    svc.tenant_user(db, tenant, body.approver_user_id, "Approver")
    if body.user_id:
        q = select(ExpenseEmployee.id).where(ExpenseEmployee.tenant_id == tenant, ExpenseEmployee.user_id == body.user_id)
        if not_id:
            q = q.where(ExpenseEmployee.id != not_id)
        if db.scalar(q):
            raise fail(409, "user_taken", "That user is already linked to another employee")


@router.post("/employees", response_model=EmployeeOut, status_code=201)
def employee_create(body: EmployeeIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    tenant = tenant_of(user)
    _check_people(db, tenant, body)
    e = ExpenseEmployee(tenant_id=tenant, **body.model_dump())
    db.add(e)
    db.flush()
    audit.record(db, actor=user, action="employee.created", entity_type="expense_employee", entity_id=str(e.id), label=e.name, request=request)
    db.commit()
    return e


@router.patch("/employees/{eid}", response_model=EmployeeOut)
def employee_update(eid: str, body: EmployeeIn, request: Request, user: User = Depends(admin), db: Session = Depends(get_db)):
    e = svc.get_employee(db, tenant_of(user), eid)
    _check_people(db, e.tenant_id, body, e.id)
    for k, v in body.model_dump().items():
        setattr(e, k, v)
    audit.record(db, actor=user, action="employee.updated", entity_type="expense_employee", entity_id=str(e.id), label=e.name, request=request)
    db.commit()
    return e


# ------------------------------------------------------------------ receipts
@router.post("/receipts", response_model=ReceiptOut, status_code=201)
async def receipt_upload(file: UploadFile = File(...), user: User = Depends(member), db: Session = Depends(get_db)):
    """Store a receipt (photo or PDF). The SHA-256 is worked out here; `used_on` names other expenses with the same file."""
    data = await file.read()
    limit = get_settings().max_receipt_mb * 1024 * 1024
    if not data:
        raise fail(422, "empty_file", "The file is empty")
    if len(data) > limit:
        raise fail(413, "too_large", f"Receipts can be at most {get_settings().max_receipt_mb} MB")
    ctype = (file.content_type or "application/octet-stream")[:120]
    if not (ctype.startswith("image/") or ctype == "application/pdf"):
        raise fail(415, "unsupported_type", "Attach a photo or a PDF")
    tenant = tenant_of(user)
    digest = hashlib.sha256(data).hexdigest()
    r = ReceiptFile(tenant_id=tenant, filename=(file.filename or "receipt")[:255], content_type=ctype, size=len(data), sha256=digest, data=data,
                    uploaded_by_user_id=user.id, created_at=utcnow())
    db.add(r)
    db.commit()
    used = db.scalars(select(Expense.number).join(ReceiptFile, ReceiptFile.id == Expense.receipt_id)
                      .where(Expense.tenant_id == tenant, ReceiptFile.sha256 == digest, Expense.status != "refused")).all()
    cash = db.scalars(select(CashEntry.number).join(ReceiptFile, ReceiptFile.id == CashEntry.receipt_id)
                      .where(CashEntry.tenant_id == tenant, ReceiptFile.sha256 == digest, CashEntry.deleted_at.is_(None))).all()
    return ReceiptOut(id=r.id, filename=r.filename, content_type=r.content_type, size=r.size, sha256=r.sha256, used_on=[*used, *cash])


@router.get("/receipts/{rid}")
def receipt_download(rid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    r = db.get(ReceiptFile, svc._uuid(rid, "Receipt"))
    if r is None or r.tenant_id != tenant_of(user):
        raise fail(404, "not_found", "Receipt not found")
    if r.uploaded_by_user_id != user.id and not svc.is_manager(user):
        uses = db.scalars(select(Expense).where(Expense.receipt_id == r.id)).all()
        if not any(svc.can_see(db, user, e) for e in uses):
            raise fail(404, "not_found", "Receipt not found")
    return Response(r.data, media_type=r.content_type, headers={"Content-Disposition": f'inline; filename="{r.filename}"'})


# ------------------------------------------------------------------ expenses
@router.get("/expenses")
def expenses_list(scope: Literal["mine", "all", "to_approve"] = Query(default="mine"), user: User = Depends(viewer), db: Session = Depends(get_db)):
    """`mine`: the person's own expenses (their employee record, or prepared by them). `all`: every expense (manager and above).
    `to_approve`: submitted claims this person decides (assigned to them; unassigned ones for a manager; every one for an admin)."""
    tenant = tenant_of(user)
    q = select(Expense).where(Expense.tenant_id == tenant).order_by(Expense.expense_date.desc(), Expense.expense_time.desc().nulls_last(), Expense.number.desc())
    if scope == "to_approve":
        rows = [e for e in db.scalars(q.where(Expense.status == "submitted")).all() if svc.can_decide(db, user, e)]
        return out_many(db, user, rows)
    if scope == "all":
        if not svc.is_manager(user):
            raise fail(403, "insufficient_level", "Requires manager access")
    else:
        emp = svc.my_employee(db, user)
        cond = Expense.created_by_user_id == user.id
        q = q.where(cond | (Expense.employee_id == emp.id)) if emp else q.where(cond)
    return out_many(db, user, list(db.scalars(q).all()))


@router.get("/expenses/{eid}")
def expense_get(eid: str, user: User = Depends(viewer), db: Session = Depends(get_db)):
    return out_one(db, user, svc.get_expense(db, user, eid))


@router.post("/expenses", status_code=201)
def expense_create(body: ExpenseIn, user: User = Depends(member), db: Session = Depends(get_db)):
    """Record a draft. Saves at the same moment take the next free number; 409 `number_busy` only if five tries clash."""
    e = svc.create(db, user, body.model_dump(exclude_unset=True))
    return _commit(db, user, e)


@router.put("/expenses/{eid}")
def expense_update(eid: str, body: ExpenseIn, user: User = Depends(member), db: Session = Depends(get_db)):
    e = svc.update(db, user, svc.get_expense(db, user, eid), body.model_dump(exclude_unset=True))
    return _commit(db, user, e)


@router.delete("/expenses/{eid}", status_code=204)
def expense_delete(eid: str, user: User = Depends(member), db: Session = Depends(get_db)):
    """Delete a draft (Odoo: drafts can be deleted)."""
    e = svc.get_expense(db, user, eid)
    svc.require_maker_or_manager(db, user, e, "delete")
    if e.status != "draft":
        raise fail(409, "not_draft", "Only a draft can be deleted")
    audit.record(db, actor=user, action="expense.deleted", entity_type="expense", entity_id=str(e.id), label=e.number, summary=e.title)
    for child in db.scalars(select(Expense).where(Expense.split_from_id == e.id)).all():
        child.split_from_id = None
    db.delete(e)
    db.commit()
    return Response(status_code=204)


@router.post("/expenses/{eid}/submit")
def expense_submit(eid: str, user: User = Depends(member), db: Session = Depends(get_db)):
    return _commit(db, user, svc.submit(db, user, svc.get_expense(db, user, eid)))


@router.post("/expenses/{eid}/approve")
def expense_approve(eid: str, body: DispositionIn, user: User = Depends(member), db: Session = Depends(get_db)):
    """The assigned approver (or an admin; with none assigned, any manager) approves a submitted claim. Never the claimant."""
    return _commit(db, user, svc.approve(db, user, svc.get_expense(db, user, eid), body.disposition))


@router.post("/expenses/{eid}/refuse")
def expense_refuse(eid: str, body: RefuseIn, user: User = Depends(member), db: Session = Depends(get_db)):
    return _commit(db, user, svc.refuse(db, user, svc.get_expense(db, user, eid), body.reason))


@router.post("/expenses/{eid}/return")
def expense_return(eid: str, body: RefuseIn, user: User = Depends(member), db: Session = Depends(get_db)):
    """Return a submitted claim to its claimant for correction (back to draft, with the reason). They correct it and submit again."""
    return _commit(db, user, svc.return_for_correction(db, user, svc.get_expense(db, user, eid), body.reason))


@router.post("/expenses/{eid}/reset")
def expense_reset(eid: str, user: User = Depends(member), db: Session = Depends(get_db)):
    return _commit(db, user, svc.reset(db, user, svc.get_expense(db, user, eid)))


@router.post("/expenses/{eid}/split")
def expense_split(eid: str, body: SplitIn, user: User = Depends(member), db: Session = Depends(get_db)):
    rows = svc.split(db, user, svc.get_expense(db, user, eid), [p.model_dump() for p in body.parts])
    db.commit()
    for r in rows:
        db.refresh(r)
    return out_many(db, user, rows)


@router.post("/expenses/{eid}/post")
def expense_post(eid: str, user: User = Depends(manager), db: Session = Depends(get_db)):
    """Send to PracFinance (contract 29). 409 `finance_not_linked` when PracFinance is not configured."""
    return _commit(db, user, svc.post(db, user, svc.get_expense(db, user, eid)))


@router.post("/expenses/{eid}/pay")
def expense_pay(eid: str, body: PayIn, user: User = Depends(manager), db: Session = Depends(get_db)):
    return _commit(db, user, svc.pay(db, user, svc.get_expense(db, user, eid), paid_on=body.paid_on, paid_via=body.paid_via,
                                     reference=body.reference, cash_book_id=body.cash_book_id))


# ------------------------------------------------------------------ PracFinance callback (contract 29)
@router.post("/int/finance/claims/{claim_id}/paid", tags=["integration"])
def finance_paid(claim_id: str, body: FinancePaidIn, caller: ServiceCaller = Depends(require_service("finance")),
                 x_prac_tenant: str | None = Header(default=None), db: Session = Depends(get_db)):
    """PracFinance paid the expense (an accountant recorded the payment there). Repeats are harmless."""
    s = get_settings()
    if x_prac_tenant is not None and x_prac_tenant not in {x for x in (s.pracauth_tenant_id, s.pracauth_tenant, "local") if x}:
        raise fail(403, "tenant_mismatch", "X-Prac-Tenant does not match this firm")
    e = svc.finance_paid(db, claim_id, amount=body.amount, paid_on=body.paid_on, reference=body.reference, finance_ref=body.finance_ref,
                         caller=caller.name)
    db.commit()
    return {"id": str(e.id), "number": e.number, "status": e.status}
