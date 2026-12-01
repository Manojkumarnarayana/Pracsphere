"""Time tracking (as in Zoho Books): projects with tasks and staff, timesheet entries, and billing time to invoices."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit
from ..deps import as_uuid, biz_manager, biz_member, biz_viewer, err, money, today_ist
from ..models import Business, Party, Project, ProjectTask, TimeEntry
from ..services import documents as D
from ..services import locks as L
from ..services import projects as PJ

router = APIRouter(prefix="/b/{bid}", tags=["projects"])


def _log(db: Session, user, b: Business, request: Request | None, action: str, etype: str, eid, label: str,  # noqa: ANN001
         summary: str = "") -> None:
    audit.record(db, actor=user, action=action, entity_type=etype, entity_id=str(eid), label=label, summary=summary or action,
                 request=request, metadata={"business_id": str(b.id)})


def _project(db: Session, b: Business, pid: str) -> Project:
    p = db.get(Project, as_uuid(pid))
    if p is None or p.business_id != b.id:
        raise err(404, "not_found", "Project not found")
    return p


class TaskIn(BaseModel):
    id: str | None = None
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    billable: bool = True
    rate: Decimal = Decimal("0")


class UserIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = ""
    rate: Decimal = Decimal("0")
    cost_rate: Decimal = Decimal("0")


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str = Field("", max_length=40)
    customer_id: str
    billing_method: Literal["fixed", "project_hours", "task_hours", "staff_hours"]
    rate: Decimal = Decimal("0")
    description: str = Field("", max_length=2000)
    cost_budget: Decimal | None = None
    revenue_budget: Decimal | None = None
    budget_hours: Decimal | None = None
    sac: str = "998311"
    tax_rate: Decimal = Decimal("18")
    status: Literal["active", "inactive"] = "active"
    users: list[UserIn] = []
    tasks: list[TaskIn] = []


def _apply(db: Session, b: Business, p: Project, body: ProjectIn) -> None:
    cust = db.get(Party, as_uuid(body.customer_id))
    if cust is None or cust.business_id != b.id or cust.kind == "vendor":
        raise err(422, "invalid_customer", "Choose the customer")
    clash = db.scalar(select(Project).where(Project.business_id == b.id, func.lower(Project.name) == body.name.strip().lower(),
                                            Project.id != p.id))
    if clash is not None:
        raise err(409, "duplicate_name", f"A project named {body.name} already exists")
    if body.billing_method in ("fixed", "project_hours") and body.rate <= 0:
        raise err(422, "rate_required", "Enter the project cost" if body.billing_method == "fixed" else "Enter the rate per hour")
    names = [u.name.strip().lower() for u in body.users]
    if len(set(names)) != len(names):
        raise err(422, "duplicate_user", "Each person can be added once")
    p.name, p.code, p.customer_id, p.billing_method = body.name.strip(), body.code.strip(), cust.id, body.billing_method
    p.rate, p.description, p.cost_budget, p.revenue_budget = body.rate, body.description, body.cost_budget, body.revenue_budget
    p.budget_hours, p.sac, p.tax_rate, p.status = body.budget_hours, body.sac.strip(), body.tax_rate, body.status
    p.users = [{"name": u.name.strip(), "email": u.email.strip(), "rate": f"{u.rate:.2f}", "cost_rate": f"{u.cost_rate:.2f}"}
               for u in body.users]
    keep = {str(t.id): t for t in p.tasks}
    new: list[ProjectTask] = []
    for i, t in enumerate(body.tasks):
        row = keep.pop(t.id, None) if t.id else None  # keep task ids so logged time stays on its task
        if row is None:
            row = ProjectTask(position=i, name=t.name)
        row.position, row.name, row.description, row.billable, row.rate = i, t.name.strip(), t.description, t.billable, t.rate
        new.append(row)
    if keep and db.scalar(select(func.count()).select_from(TimeEntry).where(TimeEntry.task_id.in_([x.id for x in keep.values()]))):
        raise err(409, "task_in_use", "Time is logged against a task you removed; move or delete that time first")
    p.tasks = new


@router.get("/projects")
def list_projects(status: str | None = None, customer_id: str | None = None, ctx=Depends(biz_viewer)) -> list[dict[str, Any]]:  # noqa: ANN001
    b, _, db = ctx
    stmt = select(Project).where(Project.business_id == b.id)
    if status:
        stmt = stmt.where(Project.status == status)
    if customer_id:
        stmt = stmt.where(Project.customer_id == as_uuid(customer_id))
    return [PJ.project_out(db, p) for p in db.scalars(stmt.order_by(Project.name))]


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    p = Project(tenant_id=b.tenant_id, business_id=b.id, name="", billing_method=body.billing_method, customer_id=as_uuid(body.customer_id))
    db.add(p)
    _apply(db, b, p, body)
    db.flush()
    _log(db, user, b, request, "project.create", "project", p.id, p.name, f"Project {p.name} ({PJ.METHODS[p.billing_method]})")
    db.commit()
    return PJ.project_out(db, p, full=True)


@router.get("/projects/{pid}")
def get_project(pid: str, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    return PJ.project_out(db, _project(db, b, pid), full=True)


@router.put("/projects/{pid}")
def update_project(pid: str, body: ProjectIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    p = _project(db, b, pid)
    _apply(db, b, p, body)
    _log(db, user, b, request, "project.update", "project", p.id, p.name, "Project changed")
    db.commit()
    return PJ.project_out(db, p, full=True)


@router.delete("/projects/{pid}", status_code=204)
def delete_project(pid: str, request: Request, ctx=Depends(biz_manager)) -> None:  # noqa: ANN001
    b, user, db = ctx
    p = _project(db, b, pid)
    if PJ.live_invoices(db, p.invoice_ids):
        raise err(409, "has_invoices", "Invoices were raised from this project; make it inactive instead")
    _log(db, user, b, request, "project.delete", "project", p.id, p.name, "Project deleted with its logged time")
    db.delete(p)
    db.commit()


class BillIn(BaseModel):
    invoice_date: date | None = None
    entry_ids: list[str] | None = None
    fixed_amount: Decimal | None = None
    group_by: Literal["project", "task", "staff", "entry"] | None = None
    status: Literal["draft", "final"] = "final"


@router.post("/projects/{pid}/bill", status_code=201)
def bill_project(pid: str, body: BillIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    p = _project(db, b, pid)
    d = body.invoice_date or today_ist()
    L.check(b, "sales", d)
    doc = PJ.bill(db, b, user, p, invoice_date=d, entry_ids=body.entry_ids, fixed_amount=body.fixed_amount,
                  group_by=body.group_by, status=body.status)
    audit.record(db, actor=user, action="document.create", entity_type=doc.doc_type, entity_id=str(doc.id),
                 label=f"Sale Invoice {doc.number}", summary=f"Sale Invoice {doc.number} from project {p.name}: {doc.grand_total}",
                 request=request, metadata={"business_id": str(b.id), "status": doc.status, "project_id": str(p.id)})
    db.commit()
    return {"invoice": D.doc_out(doc, full=True), "project": PJ.project_out(db, p, full=True)}


# ---------------------------------------------------------------- timesheet
class EntryIn(BaseModel):
    project_id: str
    task_id: str | None = None
    user_name: str = Field(min_length=1, max_length=200)
    entry_date: date
    time: str | None = None  # HH:MM or decimal hours
    start_time: str = ""
    end_time: str = ""
    billable: bool = True
    notes: str = ""


def _apply_entry(db: Session, b: Business, e: TimeEntry, body: EntryIn) -> Project:
    p = _project(db, b, body.project_id)
    task = None
    if body.task_id:
        task = next((t for t in p.tasks if str(t.id) == body.task_id), None)
        if task is None:
            raise err(422, "invalid_task", "Choose a task of this project")
    elif p.billing_method == "task_hours" and p.tasks:
        raise err(422, "task_required", "This project bills by task; choose the task")
    if body.start_time and body.end_time:
        minutes = PJ.minutes_between(body.start_time, body.end_time)
    elif body.time:
        minutes = PJ.parse_duration(body.time)
    else:
        raise err(422, "time_required", "Enter the time spent, or the start and end time")
    if p.users and not any(u.get("name", "").lower() == body.user_name.strip().lower() for u in p.users):
        raise err(422, "not_on_project", f"{body.user_name} is not on this project; add them to the project first")
    e.project_id, e.task_id, e.user_name, e.entry_date, e.minutes = p.id, task.id if task else None, body.user_name.strip(), body.entry_date, minutes
    e.start_time, e.end_time, e.notes = body.start_time, body.end_time, body.notes
    e.billable = body.billable and (task.billable if task else True)
    return p


def _entry(db: Session, b: Business, oid: str) -> TimeEntry:
    e = db.get(TimeEntry, as_uuid(oid))
    if e is None or e.business_id != b.id:
        raise err(404, "not_found", "Time entry not found")
    return e


@router.get("/time-entries")
def list_entries(date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
                 project_id: str | None = None, user_name: str | None = None,
                 status: Literal["unbilled", "invoiced", "non_billable"] | None = None, ctx=Depends(biz_viewer)) -> dict[str, Any]:  # noqa: ANN001
    b, _, db = ctx
    stmt = select(TimeEntry).where(TimeEntry.business_id == b.id)
    if date_from:
        stmt = stmt.where(TimeEntry.entry_date >= date_from)
    if date_to:
        stmt = stmt.where(TimeEntry.entry_date <= date_to)
    if project_id:
        stmt = stmt.where(TimeEntry.project_id == as_uuid(project_id))
    if user_name:
        stmt = stmt.where(func.lower(TimeEntry.user_name) == user_name.lower())
    entries = list(db.scalars(stmt.order_by(TimeEntry.entry_date.desc(), TimeEntry.created_at.desc())))
    projects = {p.id: p for p in db.scalars(select(Project).where(Project.business_id == b.id))}
    customers = {p.id: p.name for p in db.scalars(select(Party).where(Party.id.in_([x.customer_id for x in projects.values()])))}
    live = PJ.live_invoices(db, [e.invoice_id for e in entries if e.invoice_id])
    rows = []
    for e in entries:
        p = projects[e.project_id]
        r = PJ.entry_out(e, p, {t.id: t for t in p.tasks}, live)
        r["customer"] = customers.get(p.customer_id, "")
        if status and r["status"] != status:
            continue
        rows.append(r)
    mins = sum(r["minutes"] for r in rows)
    return {"items": rows, "total": len(rows),
            "totals": {"time": PJ.hhmm(mins), "billable": PJ.hhmm(sum(r["minutes"] for r in rows if r["billable"])),
                       "amount": money(sum((Decimal(r["amount"]) for r in rows), Decimal(0)))}}


@router.post("/time-entries", status_code=201)
def create_entry(body: EntryIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    e = TimeEntry(tenant_id=b.tenant_id, business_id=b.id, user_name="", entry_date=body.entry_date, minutes=0,
                  project_id=as_uuid(body.project_id))
    p = _apply_entry(db, b, e, body)
    db.add(e)
    db.flush()
    _log(db, user, b, request, "time.log", "time_entry", e.id, p.name, f"{e.user_name} logged {PJ.hhmm(e.minutes)} on {p.name}")
    db.commit()
    return PJ.entry_out(e, p, {t.id: t for t in p.tasks}, {})


@router.put("/time-entries/{oid}")
def update_entry(oid: str, body: EntryIn, request: Request, ctx=Depends(biz_member)) -> dict[str, Any]:  # noqa: ANN001
    b, user, db = ctx
    e = _entry(db, b, oid)
    if e.invoice_id and PJ.live_invoices(db, [e.invoice_id]):
        raise err(409, "invoiced", "This time is billed; delete or cancel the invoice first")
    p = _apply_entry(db, b, e, body)
    _log(db, user, b, request, "time.update", "time_entry", e.id, p.name, "Time entry changed")
    db.commit()
    return PJ.entry_out(e, p, {t.id: t for t in p.tasks}, {})


@router.delete("/time-entries/{oid}", status_code=204)
def delete_entry(oid: str, request: Request, ctx=Depends(biz_member)) -> None:  # noqa: ANN001
    b, user, db = ctx
    e = _entry(db, b, oid)
    if e.invoice_id and PJ.live_invoices(db, [e.invoice_id]):
        raise err(409, "invoiced", "This time is billed; delete or cancel the invoice first")
    _log(db, user, b, request, "time.delete", "time_entry", e.id, e.user_name, "Time entry deleted")
    db.delete(e)
    db.commit()
