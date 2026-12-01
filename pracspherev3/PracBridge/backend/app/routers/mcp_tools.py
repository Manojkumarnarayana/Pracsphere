"""MCP tools of PracBridge (contract 9), served at POST /api/mcp for pracMCP.

Read only and staff-side. Each tool runs as the signed-in person (PracAuth token, app grant, their firm). Company
names, ledgers and vouchers are client books, so they are `client_confidential`. No tool writes to Tally: writes go
through the outbox screen with maker-checker.
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..deps import tenant_of
from ..models import Company, Device, OutboxItem, SyncedRecord, User
from ..services import bridge as B
from ..vendor.prac_mcp import McpServer, ToolError

mcp = McpServer("pracbridge", "PracBridge", version="1.0", level_of=lambda ctx: ctx.user.level,
                instructions="PracBridge connects Tally (and later Busy, Marg) on client and staff PCs to PracSphere. "
                             "Tools read paired devices, companies, the synced Tally data and the approval outbox. "
                             "Tools are read only; writes to Tally are approved by a person in PracBridge.")


@dataclass
class McpCaller:
    user: User
    db: Session


def mcp_caller(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> McpCaller:
    return McpCaller(user, db)


def _company(ctx: McpCaller, cid: str) -> Company:
    import uuid

    try:
        c = ctx.db.get(Company, uuid.UUID(str(cid)))
    except ValueError:
        c = None
    if c is None or c.tenant_id != tenant_of(ctx.user):
        raise ToolError("not_found", "Company not found")
    return c


@mcp.tool("bridge_list_devices", title="Paired PCs", data_class="internal", min_level="viewer",
          description="PCs running the PracBridge desktop: online or offline, Tally reachable, agent version.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {}})
def bridge_list_devices(ctx: McpCaller, args: dict) -> dict:
    rows = ctx.db.scalars(select(Device).where(Device.tenant_id == tenant_of(ctx.user), Device.revoked_at.is_(None)))
    return {"devices": [{"id": str(d.id), "name": d.name, "hostname": d.hostname, "online": B.is_online(d),
                         "tally": (d.status or {}).get("tally", {}), "agent_version": d.agent_version,
                         "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None} for d in rows]}


@mcp.tool("bridge_list_companies", title="Tally companies", data_class="client_confidential", min_level="viewer",
          description="Companies found in Tally on the paired PCs, whether they are synced, and when they last synced.",
          input_schema={"type": "object", "additionalProperties": False,
                        "properties": {"q": {"type": "string", "maxLength": 200}}})
def bridge_list_companies(ctx: McpCaller, args: dict) -> dict:
    q = select(Company).where(Company.tenant_id == tenant_of(ctx.user))
    if args.get("q"):
        like = f"%{args['q']}%"
        q = q.where(or_(Company.name.ilike(like), Company.gstin.ilike(like)))
    return {"companies": [{"id": str(c.id), "name": c.name, "gstin": c.gstin, "subscribed": c.subscribed,
                           "last_synced_at": c.last_synced_at.isoformat() if c.last_synced_at else None}
                          for c in ctx.db.scalars(q.order_by(Company.name).limit(200))]}


@mcp.tool("bridge_search_records", title="Search synced Tally data", data_class="client_confidential", min_level="viewer",
          description="Ledgers, groups, stock items or vouchers of one company as last synced from Tally.",
          input_schema={"type": "object", "additionalProperties": False, "required": ["company_id"],
                        "properties": {"company_id": {"type": "string", "maxLength": 64},
                                       "record_type": {"type": "string", "maxLength": 30},
                                       "q": {"type": "string", "maxLength": 200},
                                       "limit": {"type": "integer", "minimum": 1, "maximum": 200}}})
def bridge_search_records(ctx: McpCaller, args: dict) -> dict:
    c = _company(ctx, args["company_id"])
    q = select(SyncedRecord).where(SyncedRecord.company_id == c.id, SyncedRecord.deleted.is_(False),
                                   SyncedRecord.record_type == (args.get("record_type") or "ledger"))
    if args.get("q"):
        like = f"%{args['q']}%"
        q = q.where(or_(SyncedRecord.name.ilike(like), SyncedRecord.parent.ilike(like)))
    rows = ctx.db.scalars(q.order_by(SyncedRecord.name).limit(int(args.get("limit") or 50)))
    return {"company": c.name, "records": [{"name": r.name, "parent": r.parent, "amount": r.amount,
                                            "voucher_date": r.voucher_date.isoformat() if r.voucher_date else None,
                                            "master_id": r.master_id} for r in rows]}


@mcp.tool("bridge_list_outbox", title="Writes waiting or done", data_class="client_confidential", min_level="viewer",
          description="Writes to Tally in the outbox: waiting for approval, approved, written, failed or rejected.",
          input_schema={"type": "object", "additionalProperties": False,
                        "properties": {"status": {"type": "string", "maxLength": 40},
                                       "limit": {"type": "integer", "minimum": 1, "maximum": 200}}})
def bridge_list_outbox(ctx: McpCaller, args: dict) -> dict:
    q = select(OutboxItem).where(OutboxItem.tenant_id == tenant_of(ctx.user))
    if args.get("status"):
        q = q.where(OutboxItem.status == args["status"])
    rows = ctx.db.scalars(q.order_by(OutboxItem.created_at.desc()).limit(int(args.get("limit") or 50)))
    return {"writes": [{"id": str(i.id), "title": i.title, "status": i.status, "source_app": i.source_app,
                        "prepared_by": i.prepared_by, "reviewed_by": i.reviewed_by, "error": i.error} for i in rows]}


router = mcp.router(caller=mcp_caller)
