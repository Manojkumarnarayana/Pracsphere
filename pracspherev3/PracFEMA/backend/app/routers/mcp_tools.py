"""MCP tools of PracFEMA (PLATFORM-CONTRACTS.md contract 9), served at POST /api/mcp for PracMCP.

Read only. Every tool calls the same route function the web app uses, with the signed-in person (PracAuth token,
app grant, their tenant), so access rules and tenant isolation are the app's own. Jobs are checklists (HARD RULE 3):
progress is "n / total done", steps carry their lock reason (evidence, maker-checker) and guidance.
Writes (create a job, tick a step with evidence) come later through the same routes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..deps import Paging
from ..models import User
from ..vendor.prac_mcp import McpServer, ToolError

mcp = McpServer("pracfema", "PracFEMA", version="1.0", instructions="PracFEMA holds FEMA / RBI reporting: foreign investment transactions, FIRMS / SMF filings and checklist jobs. Filing with the AD bank or RBI and payment of fees are done by a person.", level_of=lambda ctx: ctx.user.level)


@dataclass
class McpCaller:
    user: User
    db: Session


def mcp_caller(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> McpCaller:
    return McpCaller(user, db)


_PAN = re.compile(r"\b([A-Z]{5})([0-9]{4})([A-Z])\b")
_AADHAAR = re.compile(r"\b(\d{4})\s?(\d{4})\s?(\d{4})\b")


def mask(v: Any) -> Any:  # noqa: ANN401
    """PAN / Aadhaar-looking values in free data are masked to the last 4 (SUITE-CONTRACTS s4)."""
    if isinstance(v, str):
        v = _PAN.sub(lambda m: "XXXXXX" + m.group(2)[-3:] + m.group(3), v)
        return _AADHAAR.sub(lambda m: "XXXXXXXX" + m.group(3), v)
    if isinstance(v, dict):
        return {k: mask(x) for k, x in v.items()}
    if isinstance(v, list):
        return [mask(x) for x in v]
    return v


def call(fn, *args, **kw):  # noqa: ANN001, ANN002, ANN003, ANN201
    """Run a route function; its HTTP errors become tool errors the agent can read."""
    try:
        return fn(*args, **kw)
    except HTTPException as e:
        d = e.detail if isinstance(e.detail, dict) else {"code": f"http_{e.status_code}", "message": str(e.detail)}
        raise ToolError(str(d.get("code") or f"http_{e.status_code}"), str(d.get("message") or "")) from None


def paging(args: dict) -> Paging:
    return Paging(page=int(args.get("page") or 1), limit=int(args.get("limit") or 20))


_LIMIT = {"type": "integer", "minimum": 1, "maximum": 50, "description": "Rows per page (default 20)"}
_PAGE = {"type": "integer", "minimum": 1, "maximum": 1000}
_DAYS = {"type": "integer", "minimum": 1, "maximum": 365, "description": "Look ahead in days"}


# ---- jobs (work items) -------------------------------------------------------------------------------------------

from . import work as work_routes  # noqa: E402
from ..services import checklist  # noqa: E402


def _job_brief(d: dict) -> dict:
    p = d.get("progress") or {}
    return {"job_id": d["id"], "type": d.get("kind_label") or d.get("kind"), "title": d.get("title"), "client": d.get("party"),
            "party_id": d.get("party_id"), "reference": d.get("reference") or None, "due_date": d.get("due_date"),
            "due_level": d.get("due_level"), "status": d.get("status"), "assignee": d.get("assignee_name") or None,
            "preparer": d.get("preparer_name") or None, "checklist": f"{p.get('done', 0)} / {p.get('total', 0)} done"}


@mcp.tool("list_jobs", title="Find jobs", data_class="internal",
          description="The firm's jobs (each a checklist), soonest due first: type, client, due date, status and progress "
                      "as 'n / total done'. Use job_id with get_job.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "q": {"type": "string", "maxLength": 120, "description": "Words in the title or reference"},
              "status": {"type": "string", "enum": ["open", "done", "cancelled"]},
              "due": {"type": "string", "maxLength": 8, "description": "'overdue' or e.g. '30d' (open jobs due within 30 days)"},
              "party_id": {"type": "string", "maxLength": 64, "description": "PracHub party id of the client"},
              "kind": {"type": "string", "maxLength": 200, "description": "Work type keys, comma separated"},
              "limit": _LIMIT, "page": _PAGE}})
def list_jobs(ctx: McpCaller, args: dict) -> dict:
    due = args.get("due")
    if due and not (due == "overdue" or (due.endswith("d") and due[:-1].isdigit())):
        raise ToolError("invalid_input", "due is 'overdue' or a number of days like '30d'")
    res = call(work_routes.list_work, user=ctx.user, db=ctx.db, paging=paging(args), kind=args.get("kind"), group=None,
               party_id=args.get("party_id"), subject_type=None, subject_id=None, status=args.get("status"), due=due,
               q=args.get("q"))
    return {"jobs": [_job_brief(d) for d in res["items"]], "total": res["total"], "page": res["page"]}


@mcp.tool("get_job", title="Job with checklist and guidance", data_class="client_confidential",
          description="One job: its checklist steps (done, not applicable, locked with the reason: evidence or reviewer "
                      "approval), the guidance for each step, the usual workflow and the guidance note, and the job's "
                      "fields (identifiers masked).",
          input_schema={"type": "object", "required": ["job_id"], "additionalProperties": False,
                        "properties": {"job_id": {"type": "string", "maxLength": 64, "description": "job_id from list_jobs"}}})
def get_job(ctx: McpCaller, args: dict) -> dict:
    d = call(work_routes.get_work, wid=args["job_id"], user=ctx.user, db=ctx.db)
    t = checklist.templates().get(d.get("kind"), {})
    tsteps = {s.get("key"): s for s in t.get("steps", [])}
    g = d.get("guide") or {}
    guide = t.get("guide") or {}
    steps = [{"title": s["title"], "done": s["done"], "not_applicable": s["not_applicable"], "done_on": s.get("done_on"),
              "done_by": s.get("done_by_name") or None, "evidence_needed": s.get("evidence"),
              "evidence_value": s.get("evidence_value") or None, "after_review": s.get("after_review"),
              "locked_reason": s.get("locked_reason"), "hint": s.get("hint") or None,
              "guidance": (tsteps.get(s.get("key")) or {}).get("guidance") or None} for s in d.get("steps", [])]
    titles = {s.get("key"): s.get("title") for s in d.get("steps", [])}
    flow = g.get("flow") or [[k for k in col if k in titles] for col in guide.get("flow", [])]
    return {**_job_brief(d), "review_done": d.get("review_done"), "steps": steps,
            "workflow": [[titles.get(k, k) for k in col] for col in flow if col] or None,
            "guidance_note": (g.get("summary") or guide.get("summary") or None),
            "key_points": g.get("highlights") or guide.get("highlights") or None,
            "fields": mask(d.get("data") or {})}


# ---- FEMA / RBI reporting -------------------------------------------------------------------------------------------

from . import fema as fema_routes  # noqa: E402


@mcp.tool("deadlines", title="FEMA deadlines", data_class="internal",
          description="FEMA / RBI filings not yet filed and due within N days or overdue (FC-GPR, FC-TRS, ODI, ECB-2, FLA "
                      "...), and share allotments due for FDI received, soonest first.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {"days": _DAYS}})
def deadlines(ctx: McpCaller, args: dict) -> dict:
    items = call(fema_routes.deadlines, user=ctx.user, db=ctx.db, days=int(args.get("days") or 60))["items"]
    return {"deadlines": items[:200], "count": len(items)}


@mcp.tool("list_filings", title="FEMA filings", data_class="client_confidential",
          description="FEMA / RBI filings: form, client, period, due date, filed date, FIRMS / SMF reference, amount and "
                      "late submission fee.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "form": {"type": "string", "maxLength": 12}, "status": {"type": "string", "maxLength": 20},
              "period": {"type": "string", "maxLength": 7}, "party_id": {"type": "string", "maxLength": 64},
              "limit": _LIMIT, "page": _PAGE}})
def list_filings(ctx: McpCaller, args: dict) -> dict:
    res = call(fema_routes.list_filings, user=ctx.user, db=ctx.db, paging=paging(args), party_id=args.get("party_id"),
               form=args.get("form"), status=args.get("status"), period=args.get("period"))
    return {"filings": mask(res["items"]), "total": res["total"]}


router = mcp.router(caller=mcp_caller)  # POST /mcp, mounted under /api
