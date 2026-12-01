"""MCP tools of PracClientPortal (PLATFORM-CONTRACTS.md contract 9), served at POST /api/mcp for pracMCP.

STAFF SIDE ONLY, read only. The caller is a firm staff member signed in with PracAuth (pracMCP forwards their own
token); `auth.get_current_user` accepts only firm-tenant tokens with an `app:pracclientportal:<level>` grant, so a client
token is refused (403 wrong_tenant) exactly as on `/api/admin/*`, and the tools call the same route functions with that
staff member, so the firm scope is the app's own. The client-facing routes (`/api/me`, `/api/parties/...`, the client
dashboard) are never reachable from here.

Never returned: client passwords or password-reset links, invitation tokens, MFA secrets, client sessions, document
downloads or source-app data (invoices, documents, drafts stay in their own apps). An agent sees who has portal access
(masked e-mail), pending invitations, service requests with their messages, announcements and the service catalogue.
Inviting, approving, revoking, unlocking accounts, replying to clients and every setting stay in the web app.
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User
from ..vendor.prac_mcp import McpServer, ToolError
from . import admin as admin_routes

INSTRUCTIONS = ("PracClientPortal is what the firm's clients see. These staff-side tools show who has portal access, "
                "pending invitations, service requests raised by clients, announcements and the service catalogue. "
                "They never return client credentials, tokens or the client's own documents.")

mcp = McpServer("pracclientportal", "PracClientPortal", version="1.0", instructions=INSTRUCTIONS,
                level_of=lambda ctx: ctx.user.level)


@dataclass
class McpCaller:
    user: User
    db: Session


def mcp_caller(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> McpCaller:
    return McpCaller(user, db)


_PAN = re.compile(r"\b([A-Z]{5})([0-9]{4})([A-Z])\b")
_AADHAAR = re.compile(r"\b(\d{4})\s?(\d{4})\s?(\d{4})\b")
_EMAIL = re.compile(r"\b([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")


def mask(v: Any, emails: bool = False) -> Any:  # noqa: ANN401
    """PAN / Aadhaar-looking values are masked to the last 4 (SUITE-CONTRACTS s4); e-mail addresses keep the first letter."""
    if isinstance(v, str):
        v = _PAN.sub(lambda m: "XXXXXX" + m.group(2)[-3:] + m.group(3), v)
        v = _AADHAAR.sub(lambda m: "XXXXXXXX" + m.group(3), v)
        return _EMAIL.sub(lambda m: m.group(1) + "***@" + m.group(2), v) if emails else v
    if isinstance(v, dict):
        return {k: mask(x, emails) for k, x in v.items()}
    if isinstance(v, list):
        return [mask(x, emails) for x in v]
    return v


def call(fn, *args, **kw):  # noqa: ANN001, ANN002, ANN003, ANN201
    """Run a route function; its HTTP errors become tool errors the agent can read."""
    try:
        return jsonable_encoder(fn(*args, **kw))
    except HTTPException as e:
        d = e.detail if isinstance(e.detail, dict) else {"code": f"http_{e.status_code}", "message": str(e.detail)}
        raise ToolError(str(d.get("code") or f"http_{e.status_code}"), str(d.get("message") or "")) from None


_EMPTY = {"type": "object", "additionalProperties": False, "properties": {}}
_PAGE = {"type": "integer", "minimum": 1, "maximum": 1000}
_ID = {"type": "string", "maxLength": 64}


@mcp.tool("overview", title="Portal overview", data_class="internal", min_level="member",
          description="Counts for the firm: clients with active access, invited, invitations awaiting approval, open "
                      "service requests, and whether each source app feed is connected.",
          input_schema=_EMPTY)
def overview(ctx: McpCaller, args: dict) -> dict:  # noqa: ARG001
    return call(admin_routes.overview, user=ctx.user, db=ctx.db)


@mcp.tool("list_access", title="Client portal access", data_class="client_confidential", min_level="manager",
          description="Which client users can open the portal for which party: party, role (owner, member, viewer), "
                      "status, last sign-in, whether terms were accepted and MFA is on. E-mail addresses are masked.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "party_id": _ID, "status": {"type": "string", "maxLength": 30, "description": "active, invited, suspended, revoked"},
              "page": _PAGE, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}})
def list_access(ctx: McpCaller, args: dict) -> dict:
    res = call(admin_routes.access, user=ctx.user, db=ctx.db, party_id=args.get("party_id"), email=None,
               status=args.get("status"), page=int(args.get("page") or 1), page_size=int(args.get("limit") or 50))
    items = [{"link_id": i["id"], "party_id": i["party_id"], "party": i["party"], "role": i["role"], "status": i["status"],
              "client_name": i["client_user"]["display_name"], "client_email": i["client_user"]["email"],
              "last_login_at": i["client_user"]["last_login_at"], "terms_accepted": bool(i["client_user"]["terms_version"]),
              "mfa_enabled": i["client_user"]["mfa_enabled"], "invited_by": i["invited_by"], "invited_at": i["invited_at"],
              "activated_at": i["activated_at"], "revoked_at": i["revoked_at"]} for i in res["items"]]
    return {"access": mask(items, emails=True), "total": res["total"]}


@mcp.tool("list_invites", title="Portal invitations", data_class="client_confidential", min_level="manager",
          description="Invitations to the portal: party, e-mail (masked), role, status, who asked and who approved. No "
                      "invitation links or tokens. Default: pending and awaiting approval.",
          input_schema={"type": "object", "additionalProperties": False,
                        "properties": {"status": {"type": "string", "maxLength": 30}}})
def list_invites(ctx: McpCaller, args: dict) -> dict:
    res = call(admin_routes.invites, user=ctx.user, db=ctx.db, status=args.get("status"))
    return {"invites": mask(res["items"], emails=True), "total": len(res["items"])}


def _sr_brief(r: dict) -> dict:
    keep = ("id", "number", "party_id", "party_name", "category", "description", "preferred_date", "status", "created_at",
            "updated_at", "completed_at", "assigned_to", "pracsupport_ticket_id", "support_status", "support_pending")
    return {("service_request_id" if k == "id" else k): r.get(k) for k in keep}


@mcp.tool("list_service_requests", title="Client service requests", data_class="client_confidential", min_level="member",
          description="Service requests clients raised in the portal (a correction, a copy, a new filing ...): number, "
                      "client, category, description, status, assignee and the linked PracSupport ticket. Default: open ones.",
          input_schema={"type": "object", "additionalProperties": False, "properties": {
              "status": {"type": "string", "maxLength": 30, "description": "submitted, in_progress, waiting_on_client, completed, cancelled"},
              "party_id": _ID, "q": {"type": "string", "maxLength": 80}, "page": _PAGE}})
def list_service_requests(ctx: McpCaller, args: dict) -> dict:
    res = call(admin_routes.staff_srs, user=ctx.user, db=ctx.db, status=args.get("status"), party_id=args.get("party_id"),
               q=args.get("q"), page=int(args.get("page") or 1))
    return {"service_requests": mask([_sr_brief(r) for r in res["items"]]), "total": res["total"]}


@mcp.tool("get_service_request", title="One service request with messages", data_class="client_confidential",
          min_level="member",
          description="One service request with the conversation between the client and the firm (author, text, time). "
                      "Attachment ids only, never the files.",
          input_schema={"type": "object", "required": ["service_request_id"], "additionalProperties": False,
                        "properties": {"service_request_id": _ID}})
def get_service_request(ctx: McpCaller, args: dict) -> dict:
    try:
        uuid.UUID(str(args["service_request_id"]))
    except ValueError:
        raise ToolError("invalid_input", "service_request_id must be a UUID") from None
    r = call(admin_routes.staff_sr, args["service_request_id"], user=ctx.user, db=ctx.db)
    msgs = [{k: m.get(k) for k in ("author_kind", "author_name", "body", "attachment_ids", "created_at")} for m in r.get("messages") or []]
    return mask({**_sr_brief(r), "messages": msgs})


@mcp.tool("list_announcements", title="Portal announcements", data_class="internal", min_level="manager",
          description="Announcements published to clients: title, priority, audience (all or parties / party types), "
                      "publishing window, who created them. The body is returned as plain text.",
          input_schema=_EMPTY)
def list_announcements(ctx: McpCaller, args: dict) -> dict:  # noqa: ARG001
    res = call(admin_routes.list_announcements, user=ctx.user, db=ctx.db)
    out = []
    for a in res["items"]:
        body = re.sub(r"<[^>]+>", " ", a.get("body_html") or "")
        out.append({"id": a["id"], "title": a["title"], "body": re.sub(r"\s+", " ", body).strip()[:2000],
                    "priority": a["priority"], "audience": a["audience"], "publish_from": a["publish_from"],
                    "publish_until": a["publish_until"], "created_by": a["created_by"], "notified_at": a["notified_at"]})
    return {"announcements": out, "total": len(out)}


@mcp.tool("list_service_catalogue", title="Service catalogue", data_class="internal", min_level="member",
          description="The services clients can request in the portal: name, description, where it is routed, whether "
                      "attachments are required, whether it is a correction, active or not.",
          input_schema=_EMPTY)
def list_service_catalogue(ctx: McpCaller, args: dict) -> dict:  # noqa: ARG001
    res = call(admin_routes.list_catalogue, user=ctx.user, db=ctx.db)
    return {"services": res["items"], "total": len(res["items"])}


router = mcp.router(caller=mcp_caller)  # POST /mcp, mounted under /api
