"""PracExpenses rules (Odoo Expenses, studied 2026-11-16 on Odoo 20 with test data; spec/05-DOMAIN-RULES.md).

Who sees what
* viewer: read-only; sees the expenses of the employee they sign in as, like a member.
* member: records and submits their own expenses (the employee they sign in as) and sees them.
* manager: sees every expense of the firm; approves, refuses, posts and pays (never their own: maker-checker).
* the assigned approver (the employee's expense approver, any level from member up) approves, returns or refuses that employee's
  submitted claims; when an approver is assigned, other managers do not decide them (an admin may, and the audit says so). With no
  approver assigned, any manager decides. Posting and paying stay with managers (finance), never the claimant.
* admin: as manager, plus configuration (categories, employees and approvers, settings).

Lifecycle (Odoo 19+: no expense report, each expense moves on its own)
  draft -> submitted -> approved -> posted (sent to PracFinance) -> paid; refused from submitted or approved; returned for
  correction from submitted (back to draft with a reason; the claimant corrects and submits again); reset to draft from
  submitted, approved or refused. A company-paid expense is paid once approved (nothing is owed to the employee).
  An employee-paid expense is paid either by PracFinance (posted, then PracFinance's callback) or, when PracFinance is not
  linked, recorded as paid here. Waiting reimbursement (one definition: `waiting_reimbursement`) = employee-paid and approved
  or posted. Company-card expenses are never owed to the employee and never count in it.
  Post and Pay are safe to repeat: the expense row is locked while it changes, a repeated Post of a posted expense and a
  repeated Pay that matches the recorded payment return it unchanged, and a cash reimbursement entry is unique per expense.

Money: totals include GST (Odoo "Included taxes"): tax = total x rate / (100 + rate), rounded to paise. Mileage and per-day
categories: total = quantity x unit cost. A firm not registered under GST (settings `gst_registered` off, the default) splits no GST
out: every expense is saved with rate 0 whatever the category or the form says; the categories keep their rates for when it registers.

People present (categories with `ask_attendees`, e.g. meals): employees and guests, each with an equal share of the total (paise left
over go to the first). An employee's shares are their benefit (`benefits`). Missing people present is a policy flag, not a block.

Allocation (optional): cost centre and profit centre (the firm's lists, `expense_dimensions`), work order, client, billable to client.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import audit
from ..database import utcnow
from ..deps import fail, tenant_of
from ..models import AuditLog, Expense, ExpenseAttendee, ExpenseCategory, ExpenseDimension, ExpenseEmployee, ExpenseSettings, ReceiptFile, User
from . import categories as cat_svc
from ..vendor.pracauth_client import at_least

PAISE = Decimal("0.01")
FLAG_LABEL = {"missing_receipt": "No receipt", "duplicate_receipt": "Receipt used on another expense", "over_limit": "Over the category limit",
              "missing_attendees": "People present not recorded"}
DIMENSION_KINDS = ("cost_center", "profit_center")
BENEFIT_STATUSES = ("approved", "posted", "paid")


def q2(v: Decimal) -> Decimal:
    return Decimal(v).quantize(PAISE, rounding=ROUND_HALF_UP)


def included_tax(total: Decimal, rate: Decimal) -> Decimal:
    """GST inside a tax-inclusive total: 2,360 at 18% holds 360."""
    if not rate:
        return Decimal("0.00")
    return q2(Decimal(total) * Decimal(rate) / (Decimal(100) + Decimal(rate)))


# ------------------------------------------------------------------ lookups
def _uuid(v: str | uuid.UUID | None, what: str) -> uuid.UUID:
    try:
        return v if isinstance(v, uuid.UUID) else uuid.UUID(str(v))
    except (ValueError, TypeError):
        raise fail(404, "not_found", f"{what} not found") from None


def get_category(db: Session, tenant: str, cid: str | uuid.UUID) -> ExpenseCategory:
    c = db.get(ExpenseCategory, _uuid(cid, "Category"))
    if c is None or c.tenant_id != tenant:
        raise fail(404, "not_found", "Category not found")
    return c


def get_employee(db: Session, tenant: str, eid: str | uuid.UUID) -> ExpenseEmployee:
    e = db.get(ExpenseEmployee, _uuid(eid, "Employee"))
    if e is None or e.tenant_id != tenant:
        raise fail(404, "not_found", "Employee not found")
    return e


def tenant_user(db: Session, tenant: str, uid: str | uuid.UUID | None, what: str) -> User | None:
    if not uid:
        return None
    u = db.get(User, _uuid(uid, what))
    if u is None or (u.tenant_id or tenant) != tenant or not u.is_active:
        raise fail(422, "invalid_user", f"{what} must be an active user of this firm who has opened PracExpenses")
    return u


def settings_of(db: Session, tenant: str) -> ExpenseSettings:
    row = db.get(ExpenseSettings, tenant)
    if row is None:
        row = ExpenseSettings(tenant_id=tenant)
        db.add(row)
        db.flush()
    return row


def gst_on(db: Session, tenant: str) -> bool:
    """Whether the firm is registered under GST: only then is GST split out of an expense or a cash entry."""
    return bool(settings_of(db, tenant).gst_registered)


def effective_rate(db: Session, tenant: str, given, fallback) -> Decimal:
    """The GST rate to save: the one given, else the fallback (the category's); always 0 when the firm is not registered."""
    if not gst_on(db, tenant):
        return Decimal("0")
    return Decimal(str(given if given is not None else fallback))


def get_dimension(db: Session, tenant: str, did, kind: str) -> ExpenseDimension | None:
    if not did:
        return None
    d = db.get(ExpenseDimension, _uuid(did, "Cost or profit centre"))
    if d is None or d.tenant_id != tenant or d.kind != kind:
        raise fail(404, "not_found", f"{'Cost centre' if kind == 'cost_center' else 'Profit centre'} not found")
    return d


def my_employee(db: Session, user: User) -> ExpenseEmployee | None:
    return db.scalars(select(ExpenseEmployee).where(ExpenseEmployee.tenant_id == tenant_of(user), ExpenseEmployee.user_id == user.id,
                                                    ExpenseEmployee.active.is_(True))).first()


# ------------------------------------------------------------------ access
def is_manager(user: User) -> bool:
    return at_least(user.level, "manager")


def is_maker(db: Session, user: User, e: Expense) -> bool:
    """The person who prepared the expense or whose expense it is (they never approve, refuse, post or pay it)."""
    if e.created_by_user_id == user.id:
        return True
    emp = db.get(ExpenseEmployee, e.employee_id)
    return bool(emp and emp.user_id == user.id)


def can_see(db: Session, user: User, e: Expense) -> bool:
    """Managers see every expense; others their own and the claims assigned to them to approve."""
    return e.tenant_id == tenant_of(user) and (is_manager(user) or is_maker(db, user, e) or (e.approver_user_id is not None and e.approver_user_id == user.id))


def get_expense(db: Session, user: User, eid: str | uuid.UUID) -> Expense:
    e = db.get(Expense, _uuid(eid, "Expense"))
    if e is None or not can_see(db, user, e):
        raise fail(404, "not_found", "Expense not found")
    return e


def require_checker(db: Session, user: User, e: Expense, action: str) -> None:
    if not is_manager(user):
        raise fail(403, "insufficient_level", f"Only a manager can {action} an expense")
    if is_maker(db, user, e):
        raise fail(403, "self_approval_forbidden", f"You prepared this expense (or it is yours), so someone else must {action} it")


def waiting_reimbursement(e: Expense) -> bool:
    """Owed to the employee: paid by them, approved (or sent to PracFinance), not yet paid. The same rule on every screen."""
    return e.payment_mode == "own_account" and e.status in ("approved", "posted")


def approver_ok(user: User, e: Expense) -> bool:
    """Whether this person decides this claim: its assigned approver, an admin, or (no approver assigned) any manager."""
    if e.approver_user_id:
        return e.approver_user_id == user.id or user.level == "admin"
    return is_manager(user)


def require_approver(db: Session, user: User, e: Expense, action: str) -> None:
    if user.level == "viewer" or not approver_ok(user, e):
        if e.approver_user_id:
            name = (db.get(User, e.approver_user_id).display_name if db.get(User, e.approver_user_id) else "") or "the assigned approver"
            raise fail(403, "not_assigned_approver", f"This claim waits for {name}; only they (or an admin) can {action} it")
        raise fail(403, "insufficient_level", f"Only a manager can {action} an expense")
    if is_maker(db, user, e):
        raise fail(403, "self_approval_forbidden", f"You prepared this expense (or it is yours), so someone else must {action} it")


def can_decide(db: Session, user: User, e: Expense) -> bool:
    return e.status == "submitted" and user.level != "viewer" and approver_ok(user, e) and not is_maker(db, user, e)


def locked(db: Session, e: Expense) -> Expense:
    """The expense row again, locked until the transaction ends, so two Post or Pay requests at once run one after the other."""
    db.refresh(e, with_for_update=True)
    return e


def require_maker_or_manager(db: Session, user: User, e: Expense, action: str) -> None:
    if user.level == "viewer" or not (is_manager(user) or is_maker(db, user, e)):
        raise fail(403, "forbidden", f"You cannot {action} this expense")


# ------------------------------------------------------------------ numbering and policy
def next_number(db: Session, tenant: str, on: date) -> str:
    """The next EXP/<year>/<nnnn>. A number is never given twice: one whose expense was deleted or moved to petty cash
    stays in the audit trail (and in the petty cash remarks), so the count goes on from the highest ever issued."""
    prefix = f"EXP/{on.year}/"
    last = db.scalar(select(func.max(Expense.number)).where(Expense.tenant_id == tenant, Expense.number.like(prefix + "%")))
    issued = db.scalar(select(func.max(AuditLog.entity_label)).where(AuditLog.tenant_id == tenant, AuditLog.entity_type == "expense",
                                                                    AuditLog.entity_label.like(prefix + "%")))
    nums = [int(x.rsplit("/", 1)[1]) for x in (last, issued) if x and x.rsplit("/", 1)[1].isdigit()]
    return f"{prefix}{max(nums, default=0) + 1:04d}"


def policy_flags(db: Session, e: Expense, category: ExpenseCategory) -> str:
    flags = []
    receipt = db.get(ReceiptFile, e.receipt_id) if e.receipt_id else None
    if receipt is None and not e.bill_reference.strip() and category.unit == "unit":  # mileage / per-day: the quantity is the evidence
        flags.append("missing_receipt")
    if receipt is not None:
        root = e.split_from_id or e.id  # the parts of one split share the original receipt: not a duplicate
        dup = db.scalar(select(Expense.id).join(ReceiptFile, ReceiptFile.id == Expense.receipt_id)
                        .where(Expense.tenant_id == e.tenant_id, ReceiptFile.sha256 == receipt.sha256, Expense.id != e.id,
                               Expense.id != root, func.coalesce(Expense.split_from_id, Expense.id) != root,
                               Expense.status != "refused").limit(1))
        if dup:
            flags.append("duplicate_receipt")
    if category.limit_amount is not None and e.total > category.limit_amount:
        flags.append("over_limit")
    if category.ask_attendees and not db.scalar(select(func.count()).select_from(ExpenseAttendee).where(ExpenseAttendee.expense_id == e.id)):
        flags.append("missing_attendees")
    return ",".join(flags)


def share_out(total: Decimal, n: int) -> list[Decimal]:
    """Equal shares of a total in paise; what is left over goes to the first (1,000 among 3: 333.34, 333.33, 333.33)."""
    if n <= 0:
        return []
    each = (Decimal(total) / n).quantize(PAISE, rounding="ROUND_DOWN")
    return [q2(Decimal(total) - each * (n - 1))] + [each] * (n - 1)


def set_attendees(db: Session, e: Expense, people: list[dict] | None) -> None:
    """Replace the people present (None keeps them, recomputing the shares for the expense's total)."""
    tenant = e.tenant_id
    if people is None:
        rows = list(db.scalars(select(ExpenseAttendee).where(ExpenseAttendee.expense_id == e.id).order_by(ExpenseAttendee.position)).all())
        for r, s in zip(rows, share_out(e.total, len(rows))):
            r.share = s
        return
    clean, seen = [], set()
    for p in people:
        emp_id = p.get("employee_id")
        if emp_id:
            emp = get_employee(db, tenant, emp_id)
            key, name = ("e", emp.id), emp.name
        else:
            name = (p.get("name") or "").strip()
            if not name:
                continue
            key = ("g", name.lower())
        if key not in seen:
            seen.add(key)
            clean.append((emp.id if emp_id else None, name))
    if len(clean) > 50:
        raise fail(422, "invalid_input", "At most 50 people present")
    for r in db.scalars(select(ExpenseAttendee).where(ExpenseAttendee.expense_id == e.id)).all():
        db.delete(r)
    db.flush()
    for i, ((emp_id, name), share) in enumerate(zip(clean, share_out(e.total, len(clean)))):
        db.add(ExpenseAttendee(tenant_id=tenant, expense_id=e.id, employee_id=emp_id, name=name, share=share, position=i))
    db.flush()


# ------------------------------------------------------------------ write
def apply_fields(db: Session, user: User, e: Expense, data: dict) -> None:
    """Fill an expense from the form (create, or edit while draft). Works out total, GST, approver and policy flags."""
    tenant = tenant_of(user)
    employee = get_employee(db, tenant, data["employee_id"])
    if not employee.active:
        raise fail(422, "archived", "This employee is archived")
    if not is_manager(user) and employee.user_id != user.id:
        raise fail(403, "forbidden", "You can record expenses only for yourself")
    category = get_category(db, tenant, data["category_id"])
    if not category.active:
        raise fail(422, "archived", f"Category {category.name} is archived")
    tree = cat_svc.tree_of(db, tenant)
    if not tree.usable(tree.by_id[category.id]):
        raise fail(422, "archived", f"Category {tree.path(category)} sits under an archived category")
    cost_center = get_dimension(db, tenant, data.get("cost_center_id"), "cost_center")
    profit_center = get_dimension(db, tenant, data.get("profit_center_id"), "profit_center")
    quantity = Decimal(str(data.get("quantity") or 1))
    unit_cost = data.get("unit_cost")
    if unit_cost is not None:
        total = q2(quantity * Decimal(str(unit_cost)))
    else:
        total = q2(Decimal(str(data.get("total") or 0)))
    if total <= 0:
        raise fail(422, "invalid_total", "Enter the total (or the quantity and unit cost)")
    rate = effective_rate(db, tenant, data.get("tax_rate"), category.default_tax_rate)
    receipt_id = data.get("receipt_id")
    if receipt_id:
        r = db.get(ReceiptFile, _uuid(receipt_id, "Receipt"))
        if r is None or r.tenant_id != tenant:
            raise fail(404, "not_found", "Receipt not found")
    e.tenant_id = tenant
    e.title = (data.get("title") or "").strip() or category.name
    e.employee_id, e.category_id = employee.id, category.id
    e.expense_date = data["expense_date"]
    if "expense_time" in data:  # an edit that does not send the time keeps it
        e.expense_time = data["expense_time"]
    e.quantity, e.unit_cost = quantity, (q2(Decimal(str(unit_cost))) if unit_cost is not None else None)
    e.total, e.tax_rate, e.tax_amount = total, rate, included_tax(total, rate)
    e.payment_mode = data.get("payment_mode") or "own_account"
    e.vendor = (data.get("vendor") or "").strip()
    e.bill_reference = (data.get("bill_reference") or "").strip()
    e.receipt_id = _uuid(receipt_id, "Receipt") if receipt_id else None
    e.notes = data.get("notes") or ""
    e.approver_user_id = employee.approver_user_id
    # Allocation: only what the caller sent changes (the expense sheet sends none of it)
    if "cost_center_id" in data:
        e.cost_center_id = cost_center.id if cost_center else None
    if "profit_center_id" in data:
        e.profit_center_id = profit_center.id if profit_center else None
    for k in ("work_order", "client_name"):
        if k in data:
            setattr(e, k, (data.get(k) or "").strip())
    if "billable" in data:
        e.billable = bool(data.get("billable"))
    db.flush()
    set_attendees(db, e, data.get("attendees") if "attendees" in data else None)
    e.policy_flags = policy_flags(db, e, category)
    e.policy_disposition = ""


def create(db: Session, user: User, data: dict) -> Expense:
    # Two saves at the same moment (two people, or the expense sheet) can pick the same next number; the unique key on
    # (tenant, number) refuses the second, which then takes the following number.
    tenant = tenant_of(user)
    for attempt in range(5):
        e = Expense(created_by_user_id=user.id, status="draft", number=next_number(db, tenant, data["expense_date"]))
        sp = db.begin_nested()
        try:
            db.add(e)
            apply_fields(db, user, e, data)  # flushes the row
            sp.commit()
            break
        except IntegrityError:
            sp.rollback()
            if attempt == 4:
                raise fail(409, "number_busy", "Many expenses are being saved at once; save again") from None
        except Exception:
            sp.rollback()
            raise
    audit.record(db, actor=user, action="expense.created", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=f"{e.title}: {e.total}")
    return e


def update(db: Session, user: User, e: Expense, data: dict) -> Expense:
    require_maker_or_manager(db, user, e, "edit")
    if e.status != "draft":
        raise fail(409, "not_draft", "Only a draft can be edited; reset it to draft first")
    apply_fields(db, user, e, data)
    audit.record(db, actor=user, action="expense.updated", entity_type="expense", entity_id=str(e.id), label=e.number, summary=f"{e.title}: {e.total}")
    return e


def submit(db: Session, user: User, e: Expense) -> Expense:
    require_maker_or_manager(db, user, e, "submit")
    if e.status != "draft":
        raise fail(409, "bad_status", "Only a draft can be submitted")
    category = db.get(ExpenseCategory, e.category_id)
    e.policy_flags = policy_flags(db, e, category)
    emp = db.get(ExpenseEmployee, e.employee_id)
    e.approver_user_id = emp.approver_user_id if emp else e.approver_user_id
    e.status, e.submitted_at = "submitted", utcnow()
    audit.record(db, actor=user, action="expense.submitted", entity_type="expense", entity_id=str(e.id), label=e.number, summary=e.title)
    return e


def approve(db: Session, user: User, e: Expense, disposition: str | None) -> Expense:
    require_approver(db, user, e, "approve")
    if e.status != "submitted":
        raise fail(409, "bad_status", "Only a submitted expense can be approved")
    if e.policy_flags and not (disposition or "").strip():
        labels = ", ".join(FLAG_LABEL.get(f, f) for f in e.policy_flags.split(","))
        raise fail(422, "disposition_required", f"Policy: {labels}. Record why it is approved")
    e.policy_disposition = (disposition or "").strip()
    e.status, e.approved_by_user_id, e.approved_at = "approved", user.id, utcnow()
    if e.payment_mode == "company_account":  # paid with the company card: nothing is owed to the employee
        e.status, e.paid_on, e.paid_via, e.paid_by_user_id = "paid", e.expense_date, "company_card", user.id
    on_behalf = e.approver_user_id and e.approver_user_id != user.id
    audit.record(db, actor=user, action="expense.approved", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=e.title + (f" (disposition: {e.policy_disposition})" if e.policy_disposition else "")
                 + (" (admin, in place of the assigned approver)" if on_behalf else ""))
    return e


def refuse(db: Session, user: User, e: Expense, reason: str) -> Expense:
    if e.status == "approved":  # refusing after approval is a finance decision: any manager but the claimant
        require_checker(db, user, e, "refuse")
    else:
        require_approver(db, user, e, "refuse")
    if e.status not in ("submitted", "approved"):
        raise fail(409, "bad_status", "Only a submitted or approved expense can be refused")
    e.status, e.refused_reason, e.refused_by_user_id, e.refused_at = "refused", reason.strip(), user.id, utcnow()
    audit.record(db, actor=user, action="expense.refused", entity_type="expense", entity_id=str(e.id), label=e.number, summary=reason.strip())
    return e


def return_for_correction(db: Session, user: User, e: Expense, reason: str) -> Expense:
    """The approver sends a submitted claim back to its claimant as a draft, saying what to correct. The claimant edits and submits
    again; the reason stays on the expense (and in the audit trail) so both sides see the history."""
    require_approver(db, user, e, "return")
    if e.status != "submitted":
        raise fail(409, "bad_status", "Only a submitted expense can be returned for correction")
    if len(reason.strip()) < 3:
        raise fail(422, "reason_required", "Say what to correct")
    e.status, e.submitted_at = "draft", None
    e.returned_reason, e.returned_by_user_id, e.returned_at = reason.strip(), user.id, utcnow()
    audit.record(db, actor=user, action="expense.returned", entity_type="expense", entity_id=str(e.id), label=e.number, summary=reason.strip())
    return e


def reset(db: Session, user: User, e: Expense) -> Expense:
    require_maker_or_manager(db, user, e, "reset")
    if e.status not in ("submitted", "approved", "refused"):
        raise fail(409, "bad_status", "Only a submitted, approved or refused expense can go back to draft")
    e.status = "draft"
    e.submitted_at = e.approved_at = e.refused_at = None
    e.approved_by_user_id = e.refused_by_user_id = None
    e.refused_reason = e.policy_disposition = ""
    audit.record(db, actor=user, action="expense.reset", entity_type="expense", entity_id=str(e.id), label=e.number, summary=e.title)
    return e


def split(db: Session, user: User, e: Expense, parts: list[dict]) -> list[Expense]:
    """Odoo "Split": parts that add up to the total; each may change category, employee and GST. The first part stays on this
    expense; the others are new expenses with the same status, marked as split from it."""
    require_maker_or_manager(db, user, e, "split")
    if e.status not in ("draft", "submitted", "approved"):
        raise fail(409, "bad_status", "Only a draft, submitted or approved expense can be split")
    if len(parts) < 2:
        raise fail(422, "invalid_input", "Split into at least two parts")
    amounts = [q2(Decimal(str(p["total"]))) for p in parts]
    if any(a <= 0 for a in amounts):
        raise fail(422, "invalid_input", "Every part needs an amount greater than zero")
    if sum(amounts) != e.total:
        raise fail(422, "split_mismatch", f"The parts must add up to the total {e.total}")
    tenant = e.tenant_id
    out = [e]
    for i, (p, amount) in enumerate(zip(parts, amounts)):
        category = get_category(db, tenant, p.get("category_id") or e.category_id)
        employee = get_employee(db, tenant, p.get("employee_id") or e.employee_id)
        rate = effective_rate(db, tenant, p.get("tax_rate"), e.tax_rate)
        if i == 0:
            target = e
        else:
            target = Expense(tenant_id=tenant, number=next_number(db, tenant, e.expense_date), expense_date=e.expense_date, expense_time=e.expense_time, payment_mode=e.payment_mode,
                             vendor=e.vendor, bill_reference=e.bill_reference, receipt_id=e.receipt_id, notes=e.notes, status=e.status,
                             created_by_user_id=e.created_by_user_id, submitted_at=e.submitted_at, approved_by_user_id=e.approved_by_user_id,
                             approved_at=e.approved_at, policy_disposition=e.policy_disposition, split_from_id=e.id,
                             cost_center_id=e.cost_center_id, profit_center_id=e.profit_center_id, work_order=e.work_order,
                             client_name=e.client_name, billable=e.billable)
            db.add(target)
        target.title = (p.get("title") or "").strip() or (e.title if i == 0 else f"{e.title} (part {i + 1})")
        target.category_id, target.employee_id, target.approver_user_id = category.id, employee.id, employee.approver_user_id
        target.quantity, target.unit_cost = Decimal("1"), None
        target.total, target.tax_rate, target.tax_amount = amount, rate, included_tax(amount, rate)
        db.flush()
        if i == 0:  # the people present stay on the first part, sharing its new amount
            set_attendees(db, target, None)
        target.policy_flags = policy_flags(db, target, category)
        if i:
            out.append(target)
    audit.record(db, actor=user, action="expense.split", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=f"Split into {', '.join(x.number for x in out)}")
    return out


def post(db: Session, user: User, e: Expense) -> Expense:
    """Send an approved employee-paid expense to PracFinance (contract 29). PracFinance pays it and calls back."""
    from . import finance

    require_checker(db, user, e, "post")
    e = locked(db, e)
    if e.status in ("posted", "paid") and e.sent_at is not None:  # a repeat (double click, retry): already sent, nothing more
        return e
    if e.status != "approved":
        raise fail(409, "bad_status", "Only an approved expense can be posted")
    if e.payment_mode != "own_account":
        raise fail(409, "company_paid", "A company-paid expense is already paid")
    if not finance.configured():
        raise fail(409, "finance_not_linked", "PracFinance is not linked (FINANCE_URL / FINANCE_SERVICE_KEY); record the payment here with Pay")
    emp = db.get(ExpenseEmployee, e.employee_id)
    cat = db.get(ExpenseCategory, e.category_id)
    st = settings_of(db, e.tenant_id)
    try:
        ans = finance.send_reimbursement(expense_id=str(e.id), employee_id=str(emp.id), employee_code=emp.code, title=f"{e.number} {e.title}",
                                         entity=st.finance_entity, spent_on=e.expense_date.isoformat(), total=e.total, gst_amount=e.tax_amount,
                                         description=_finance_description(db, cat, e))
    except finance.FinanceError as exc:
        raise fail(exc.status, "finance_error", exc.message) from None
    e.status, e.sent_at = "posted", utcnow()
    e.finance_ref, e.finance_status = str(ans.get("finance_ref") or ""), str(ans.get("status") or "")
    audit.record(db, actor=user, action="expense.posted", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=f"Sent to PracFinance as {e.finance_ref} ({e.finance_status})")
    return e


def pay(db: Session, user: User, e: Expense, *, paid_on: date, paid_via: str, reference: str, cash_book_id: str | None = None) -> Expense:
    """Record the payment to the employee here, when PracFinance is not the one paying (not linked, or the expense was not sent).
    Paid by cash from a petty cash book: the cash out is written in that book (services/petty_cash.reimburse)."""
    require_checker(db, user, e, "pay")
    e = locked(db, e)
    if e.status == "paid":  # a repeat of the same payment changes nothing; a different one is refused
        same = e.paid_via == paid_via and e.paid_on == paid_on and (not reference.strip() or reference.strip() == e.paid_reference)
        if same:
            return e
        raise fail(409, "already_paid", f"{e.number} is already paid ({e.paid_via} on {e.paid_on.isoformat() if e.paid_on else ''} "
                                        f"{e.paid_reference}); the payment is not recorded again")
    if e.status == "posted":
        raise fail(409, "paid_in_finance", f"This expense was sent to PracFinance ({e.finance_ref}); it is paid there")
    if e.status != "approved" or e.payment_mode != "own_account":
        raise fail(409, "bad_status", "Only an approved employee-paid expense can be paid")
    if cash_book_id and paid_via != "cash":
        raise fail(422, "invalid_input", "A petty cash book is used only when the expense is paid by cash")
    if paid_via == "bank" and not reference.strip():
        raise fail(422, "reference_required", "Enter the bank transfer reference (UTR or cheque number)")
    if cash_book_id:
        from . import petty_cash

        entry = petty_cash.reimburse(db, user, e, cash_book_id, paid_on, reference)
        reference = reference.strip() or entry.number
    e.status, e.paid_on, e.paid_via, e.paid_reference, e.paid_by_user_id = "paid", paid_on, paid_via, reference.strip(), user.id
    audit.record(db, actor=user, action="expense.paid", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=f"Paid {e.total} by {paid_via} on {paid_on.isoformat()} {reference}".strip())
    return e


def finance_paid(db: Session, expense_id: str, *, amount: Decimal, paid_on: date, reference: str, finance_ref: str, caller: str) -> Expense:
    """PracFinance's callback: the accountant paid the expense there. A repeat changes nothing."""
    e = db.get(Expense, _uuid(expense_id, "Expense"))
    if e is None:
        raise fail(404, "not_found", "Expense not found")
    if e.status == "paid":
        return e
    if e.status != "posted":
        raise fail(409, "bad_status", "This expense is not waiting for payment in PracFinance")
    if q2(amount) != e.total:
        raise fail(422, "amount_mismatch", f"Amount {amount} differs from the expense total {e.total}")
    e.status, e.paid_on, e.paid_via, e.paid_reference, e.finance_status = "paid", paid_on, "pracfinance", reference or finance_ref, "paid"
    audit.record(db, actor=audit.SystemActor(caller, "service"), action="expense.paid", entity_type="expense", entity_id=str(e.id), label=e.number,
                 summary=f"Paid in PracFinance ({finance_ref}) on {paid_on.isoformat()}", tenant_id=e.tenant_id)
    return e


def _finance_description(db: Session, cat: ExpenseCategory, e: Expense) -> str:
    tree = cat_svc.tree_of(db, e.tenant_id)
    ledger = tree.ledger(tree.by_id[cat.id])
    return f"{tree.path(cat)}{' / ' + ledger if ledger else ''}: {e.title}"


def benefits(db: Session, tenant: str, date_from: date | None, date_to: date | None) -> dict:
    """Each employee's shares of the expenses they were present at (approved, posted or paid), by category; guests in one line."""
    q = (select(ExpenseAttendee, Expense).join(Expense, Expense.id == ExpenseAttendee.expense_id)
         .where(ExpenseAttendee.tenant_id == tenant, Expense.status.in_(BENEFIT_STATUSES)))
    if date_from:
        q = q.where(Expense.expense_date >= date_from)
    if date_to:
        q = q.where(Expense.expense_date <= date_to)
    tree = cat_svc.tree_of(db, tenant)
    people: dict = {}
    guests = {"count": 0, "amount": Decimal("0")}
    for a, e in db.execute(q).all():
        if a.employee_id is None:
            guests["count"] += 1
            guests["amount"] += a.share
            continue
        p = people.setdefault(a.employee_id, {"employee_id": a.employee_id, "name": a.name, "count": 0, "amount": Decimal("0"), "by_category": {}})
        c = tree.by_id.get(e.category_id)
        top = tree.chain(c)[0].name if c else ""
        p["count"] += 1
        p["amount"] += a.share
        p["by_category"][top] = p["by_category"].get(top, Decimal("0")) + a.share
    emps = {x.id: x for x in db.scalars(select(ExpenseEmployee).where(ExpenseEmployee.id.in_(list(people)))).all()} if people else {}
    rows = []
    for p in sorted(people.values(), key=lambda x: (-x["amount"], x["name"])):
        emp = emps.get(p["employee_id"])
        rows.append({**p, "name": emp.name if emp else p["name"], "code": emp.code if emp else "", "department": emp.department if emp else "",
                     "by_category": [{"category": k, "amount": v} for k, v in sorted(p["by_category"].items())]})
    return {"rows": rows, "guests": guests}


def now() -> datetime:
    return utcnow()
