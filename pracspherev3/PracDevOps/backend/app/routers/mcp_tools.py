"""MCP tools of PracDevOps (PLATFORM-CONTRACTS.md contract 9), POST /api/mcp, for PracMCP.

Read only, managers and admins: stack status, last deploy / backup per stack, recent jobs (failed ones by default).
There is deliberately no tool that deploys, restarts, backs up, restores, deletes or changes the schedule: those stay
human actions in the PracDevOps console. Job logs are not returned (they hold raw docker / git output).
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import BackupRecord, Job, User
from ..stacks import CATALOG, get_stack
from ..vendor.prac_mcp import McpServer, ToolError
from . import ops as ops_routes

INSTRUCTIONS = ("PracDevOps runs the Docker stacks of every PracSphere app on the Windows host. These tools only read: "
                "stack status, the last deploy and backup of each stack, and recent jobs. Deploys, restarts, backups, "
                "restores and deletes are done by a person in the PracDevOps console.")

mcp = McpServer("pracdevops", "PracDevOps", version="1.0", instructions=INSTRUCTIONS, level_of=lambda ctx: ctx.level)


@dataclass
class McpCaller:
    user: User
    level: str
    db: Session


def mcp_caller(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> McpCaller:
    return McpCaller(user, user.level, db)


def _stack(name):  # noqa: ANN001, ANN202
    s = get_stack(str(name or ""))
    if s is None:
        raise ToolError("unknown_stack", f"{name} is not a managed stack; see list_stacks")
    return s


def _last_jobs(db: Session, kind: str) -> dict[str, Job]:
    out: dict[str, Job] = {}
    for j in db.scalars(select(Job).where(Job.kind == kind).order_by(Job.created_at.asc())).all():
        out[j.stack] = j
    return out


def _brief_job(j: Job | None) -> dict | None:
    if j is None:
        return None
    d = ops_routes._job_out(j)  # noqa: SLF001  (never with the log)
    return {k: d[k] for k in ("id", "kind", "stack", "status", "requested_by", "trigger", "created_at", "finished_at")}


def _brief_backup(b: BackupRecord | None) -> dict | None:
    if b is None:
        return None
    d = ops_routes._backup_out(b)  # noqa: SLF001
    return {k: d[k] for k in ("id", "stack", "service", "filename", "kind", "size_bytes", "created_at", "verified_ok", "file_present")}


_NAME = {"type": "string", "maxLength": 60, "description": "Stack name from list_stacks, for example pracROC"}


@mcp.tool("list_stacks", title="Stacks and their status", data_class="internal", min_level="manager",
          description="Every managed Docker stack: group, running state and health, plus its last deploy and last backup.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "group": {"type": "string", "maxLength": 20, "description": "platform, compliance, finance, apps or si"},
              "fresh": {"type": "boolean", "description": "Ask Docker now instead of the short status cache"}}})
def list_stacks(ctx: McpCaller, args: dict) -> dict:
    stacks = [s for s in CATALOG if not args.get("group") or s.group == args["group"]]
    with ThreadPoolExecutor(max_workers=6) as pool:
        states = list(pool.map(lambda s: ops_routes._status(s, bool(args.get("fresh"))), stacks))  # noqa: SLF001
    backups = ops_routes._last_backups(ctx.db)  # noqa: SLF001
    deploys = _last_jobs(ctx.db, "deploy")
    out = []
    for s, st in zip(stacks, states):
        out.append({"name": s.name, "group": s.group, "web_port": s.web, "state": st,
                    "last_deploy": _brief_job(deploys.get(s.name)), "last_backup": _brief_backup(backups.get(s.name))})
    return {"stacks": out, "count": len(out)}


@mcp.tool("stack_status", title="One stack", data_class="internal", min_level="manager",
          description="Live status of one stack (services, state, health, ports), its last deploy and its last five backups.",
          input_schema={"type": "object", "required": ["stack"], "additionalProperties": False, "properties": {"stack": _NAME}})
def stack_status(ctx: McpCaller, args: dict) -> dict:
    s = _stack(args["stack"])
    st = ops_routes._status(s, fresh=True)  # noqa: SLF001
    backups = ctx.db.scalars(select(BackupRecord).where(BackupRecord.stack == s.name)
                             .order_by(BackupRecord.created_at.desc()).limit(5)).all()
    return {"name": s.name, "group": s.group, "state": st, "last_deploy": _brief_job(_last_jobs(ctx.db, "deploy").get(s.name)),
            "backups": [_brief_backup(b) for b in backups]}


@mcp.tool("list_backups", title="Backups", data_class="internal", min_level="manager",
          description="Database backups, newest first, with size, verification result and whether the file is still there.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "stack": _NAME, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}})
def list_backups(ctx: McpCaller, args: dict) -> dict:
    q = select(BackupRecord).order_by(BackupRecord.created_at.desc()).limit(int(args.get("limit") or 20))
    if args.get("stack"):
        q = q.where(BackupRecord.stack == _stack(args["stack"]).name)
    rows = ctx.db.scalars(q).all()
    return {"backups": [_brief_backup(b) for b in rows], "count": len(rows)}


@mcp.tool("list_jobs", title="Recent jobs", data_class="internal", min_level="manager",
          description="Deploy, backup, restore, verify and refresh jobs, newest first. Failed jobs only unless status says "
                      "otherwise. Logs are in the console.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "stack": _NAME,
              "status": {"type": "string", "enum": ["failed", "ok", "running", "queued", "any"]},
              "limit": {"type": "integer", "minimum": 1, "maximum": 50}}})
def list_jobs(ctx: McpCaller, args: dict) -> dict:
    q = select(Job).order_by(Job.created_at.desc()).limit(int(args.get("limit") or 20))
    status = args.get("status") or "failed"
    if status != "any":
        q = q.where(Job.status == status)
    if args.get("stack"):
        q = q.where(Job.stack == _stack(args["stack"]).name)
    rows = ctx.db.scalars(q).all()
    return {"jobs": [{**_brief_job(j), "result": j.result} for j in rows], "count": len(rows)}


router = mcp.router(caller=mcp_caller)  # POST /mcp, mounted under /api
