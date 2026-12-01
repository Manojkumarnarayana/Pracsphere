"""MCP tools of PracTax (PLATFORM-CONTRACTS.md contract 9), served at POST /api/mcp for PracMCP.

Read-only first slice: assessees (PAN masked to the last 4), the generated compliance calendar, ITR filings, TDS
returns and income-tax notices. The caller is the signed-in person (`deps.current_user`; level = access_level, which in
pracauth mode is re-applied from the app:practax grant). PracTax has one firm per deployment. Filing on the e-filing
portal, e-verification (Aadhaar OTP / DSC / EVC) and payment are always done by a person.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .database import get_db
from .deps import current_user
from .models import Client, ITRFiling, Notice, TDSReturn, User
from .vendor.prac_mcp import McpServer, ToolError

INSTRUCTIONS = ("PracTax keeps income-tax work for the firm's clients: assessees, the compliance calendar (ITR, advance "
                "tax, TDS deposits and returns, certificates), ITR filings, TDS returns and notices. Use find_clients first "
                "and pass client_id on. PAN is shown masked. Filing, e-verification and payment are done by a person.")

mcp = McpServer("practax", "PracTax", version="1.0", instructions=INSTRUCTIONS, level_of=lambda ctx: ctx.level)


@dataclass
class McpCaller:
    user: User
    level: str
    db: Session


def mcp_caller(db: Session = Depends(get_db), user: User = Depends(current_user)) -> McpCaller:
    level = "admin" if user.is_admin and (user.access_level or "member") != "viewer" else (user.access_level or "member")
    return McpCaller(user, level, db)


def mask(v: str | None) -> str | None:
    return ("X" * (len(v) - 4) + v[-4:]) if v and len(v) > 4 else None


def _d(v) -> str | None:
    return v.isoformat() if v else None


def _client(ctx: McpCaller, cid) -> Client:
    try:
        c = ctx.db.get(Client, int(cid))
    except (TypeError, ValueError):
        raise ToolError("invalid_input", "client_id must be a number from find_clients") from None
    if c is None:
        raise ToolError("not_found", "No such client")
    return c


_LIMIT = {"type": "integer", "minimum": 1, "maximum": 50, "description": "Rows to return (default 20)"}
_CID = {"type": "integer", "minimum": 1, "description": "client_id from find_clients"}


@mcp.tool("find_clients", title="Find assessees", data_class="internal",
          description="Search the firm's income-tax clients by name or PAN (PAN shown masked). Returns client_id, entity "
                      "type and what applies to them (TDS deductor, advance tax, tax audit, transfer pricing).",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "q": {"type": "string", "maxLength": 120, "description": "Part of the name, or the full PAN"},
              "entity_type": {"type": "string", "enum": ["individual", "huf", "firm", "company"]},
              "limit": _LIMIT}})
def find_clients(ctx: McpCaller, args: dict) -> dict:
    q = ctx.db.query(Client).filter(Client.active.is_(True))
    if args.get("q"):
        text = args["q"].strip()
        q = q.filter(or_(Client.name.ilike(f"%{text}%"), Client.pan == text.upper()))
    if args.get("entity_type"):
        q = q.filter(Client.entity_type == args["entity_type"])
    rows = q.order_by(Client.name).limit(int(args.get("limit") or 20)).all()
    return {"clients": [{"client_id": c.id, "name": c.name, "pan_masked": mask(c.pan), "entity_type": c.entity_type,
                         "resident": c.resident, "tds_deductor": c.is_tds_deductor, "tds_forms": c.tds_forms or "",
                         "advance_tax": c.advance_tax_applicable, "tax_audit": c.tax_audit_applicable,
                         "transfer_pricing": c.tp_applicable, "party_id": c.party_id} for c in rows],
            "count": len(rows)}


@mcp.tool("compliance_calendar", title="Compliance calendar", data_class="internal",
          description="Due dates generated for each client (ITR, advance tax instalments, TDS deposits, TDS returns, "
                      "Form 16/16A) with status (done, due, overdue...), earliest first. Default: next 30 days plus overdue.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "client_id": _CID, "days": {"type": "integer", "minimum": 1, "maximum": 366},
              "category": {"type": "string", "maxLength": 30, "description": "For example itr, advance_tax, tds_return"},
              "include_done": {"type": "boolean"}, "limit": _LIMIT}})
def compliance_calendar(ctx: McpCaller, args: dict) -> dict:
    from .services import events_for, prev_fy
    from .tax.util import fy_of

    today = date.today()
    q = ctx.db.query(Client).filter(Client.active.is_(True))
    if args.get("client_id"):
        q = q.filter(Client.id == _client(ctx, args["client_id"]).id)
    cur = fy_of(today)
    events = events_for(ctx.db, q.all(), [prev_fy(cur), cur], today)
    until = today + timedelta(days=int(args.get("days") or 30))
    out = []
    for e in events:
        done = e["completed_via"] is not None
        if e["due_date"] > until or (done and not args.get("include_done")):
            continue
        if not done and e["due_date"] < today - timedelta(days=366):
            continue
        if args.get("category") and e["category"] != args["category"]:
            continue
        out.append({"client_id": e["client_id"], "client": e["client_name"], "category": e["category"],
                    "title": e.get("title") or e.get("label") or e.get("code"), "fy": e["fy"],
                    "due_date": _d(e["due_date"]), "status": e["status"], "days_left": e["days_left"],
                    "completed_via": e["completed_via"]})
        if len(out) >= int(args.get("limit") or 20):
            break
    return {"events": out, "count": len(out), "as_of": today.isoformat()}


@mcp.tool("list_itr_filings", title="ITR filings", data_class="internal",
          description="ITR filings by assessment year with form, status, due date, filed date, acknowledgement number, "
                      "overdue and days left, plus the statuses it can move to next.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "client_id": _CID, "ay": {"type": "string", "maxLength": 7, "description": "Assessment year, e.g. 2026-27"},
              "status": {"type": "string", "maxLength": 20}, "open_only": {"type": "boolean"}, "limit": _LIMIT}})
def list_itr_filings(ctx: McpCaller, args: dict) -> dict:
    from .routers.itr import _out

    q = ctx.db.query(ITRFiling, Client).join(Client, Client.id == ITRFiling.client_id)
    if args.get("client_id"):
        q = q.filter(ITRFiling.client_id == _client(ctx, args["client_id"]).id)
    if args.get("ay"):
        q = q.filter(ITRFiling.ay == args["ay"])
    if args.get("status"):
        q = q.filter(ITRFiling.status == args["status"])
    out, today = [], date.today()
    for f, c in q.order_by(ITRFiling.due_date, Client.name).all():
        d = _out(f, c.name, today)
        if args.get("open_only") and f.filed_date is not None:
            continue
        out.append({"itr_id": f.id, "client_id": c.id, "client": c.name, "ay": f.ay, "form": f.form_filed or f.form_suggested,
                    "status": f.status, "due_date": _d(f.due_date), "filed_date": _d(f.filed_date),
                    "ack_number": f.ack_number, "revised": f.is_revised, "overdue": d["overdue"],
                    "days_left": d["days_left"], "next_statuses": d["next_statuses"]})
        if len(out) >= int(args.get("limit") or 20):
            break
    return {"filings": out, "count": len(out)}


@mcp.tool("list_tds_returns", title="TDS returns", data_class="internal",
          description="Quarterly TDS/TCS returns (24Q, 26Q, 27Q, 27EQ) with status, filed date, token number and whether "
                      "Form 16/16A certificates were issued.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "client_id": _CID, "fy": {"type": "string", "maxLength": 7, "description": "e.g. 2025-26"},
              "status": {"type": "string", "maxLength": 20}, "limit": _LIMIT}})
def list_tds_returns(ctx: McpCaller, args: dict) -> dict:
    q = ctx.db.query(TDSReturn, Client).join(Client, Client.id == TDSReturn.client_id)
    if args.get("client_id"):
        q = q.filter(TDSReturn.client_id == _client(ctx, args["client_id"]).id)
    if args.get("fy"):
        q = q.filter(TDSReturn.fy == args["fy"])
    if args.get("status"):
        q = q.filter(TDSReturn.status == args["status"])
    rows = q.order_by(TDSReturn.fy.desc(), TDSReturn.quarter.desc(), Client.name).limit(int(args.get("limit") or 20)).all()
    return {"returns": [{"tds_return_id": r.id, "client_id": c.id, "client": c.name, "fy": r.fy, "quarter": r.quarter,
                         "form": r.form, "status": r.status, "filed_date": _d(r.filed_date), "token_number": r.token_number,
                         "certificates_issued": _d(r.certificates_issued_date)} for r, c in rows], "count": len(rows)}


@mcp.tool("list_notices", title="Income-tax notices", data_class="client_confidential",
          description="Notices with section, DIN, dates received and reply due, status and any demand amount (INR), "
                      "reply-due first. Default: open notices only.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "client_id": _CID, "status": {"type": "string", "maxLength": 20},
              "include_closed": {"type": "boolean"}, "limit": _LIMIT}})
def list_notices(ctx: McpCaller, args: dict) -> dict:
    q = ctx.db.query(Notice, Client).join(Client, Client.id == Notice.client_id)
    if args.get("client_id"):
        q = q.filter(Notice.client_id == _client(ctx, args["client_id"]).id)
    if args.get("status"):
        q = q.filter(Notice.status == args["status"])
    elif not args.get("include_closed"):
        q = q.filter(Notice.status.notin_(("closed",)))
    rows = q.order_by(Notice.response_due_date.is_(None), Notice.response_due_date, Notice.received_date).limit(
        int(args.get("limit") or 20)).all()
    today = date.today()
    return {"notices": [{"notice_id": n.id, "client_id": c.id, "client": c.name, "ay": n.ay, "section": n.section,
                         "din": n.din, "notice_date": _d(n.notice_date), "received_date": _d(n.received_date),
                         "reply_due": _d(n.response_due_date), "status": n.status, "reply_date": _d(n.reply_date),
                         "demand_amount": float(n.demand_amount) if n.demand_amount is not None else None,
                         "overdue": bool(n.response_due_date and n.response_due_date < today and not n.reply_date)}
                        for n, c in rows], "count": len(rows)}


router = mcp.router(caller=mcp_caller, path="/api/mcp")
