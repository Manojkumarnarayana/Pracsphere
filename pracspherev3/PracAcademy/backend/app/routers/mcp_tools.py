"""MCP tools of PracAcademy (contract 9), served at POST /api/mcp for pracMCP.

Read only, as the signed-in person (PracAuth token, app grant, their firm): an agent sees exactly the articles and
courses that person can open. Knowledge articles and courses are the firm's internal material (``internal``);
attendee progress is about staff, so it needs manager level.
"""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User
from ..services import knowledge as kn
from ..vendor.prac_mcp import McpServer, ToolError
from . import learning as lr

mcp = McpServer("pracacademy", "PracAcademy", version="1.0", level_of=lambda ctx: ctx.user.level,
                instructions="PracAcademy is the firm's knowledge base (articles in Workspace, Shared and Private trees) "
                             "and its training (courses with contents, quizzes and progress). Tools are read only and see "
                             "only what the signed-in person can open; writing articles and courses is done by a person.")


@dataclass
class McpCaller:
    user: User
    db: Session


def mcp_caller(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> McpCaller:
    return McpCaller(user, db)


def _call(fn, *args, **kw):  # noqa: ANN001, ANN002, ANN003, ANN201
    try:
        return fn(*args, **kw)
    except HTTPException as e:
        d = e.detail if isinstance(e.detail, dict) else {"code": f"http_{e.status_code}", "message": str(e.detail)}
        raise ToolError(str(d.get("code") or f"http_{e.status_code}"), str(d.get("message") or "")) from None


@mcp.tool("knowledge_search", title="Search the knowledge base", data_class="internal", min_level="viewer",
          description="Search the articles the person can open by words in the title or text. Returns id, title, "
                      "section (workspace/shared/private), path of parent articles and a snippet.",
          input_schema={"type": "object", "additionalProperties": False, "required": ["query"],
                        "properties": {"query": {"type": "string", "minLength": 1, "maxLength": 200},
                                       "limit": {"type": "integer", "minimum": 1, "maximum": 50}}})
def knowledge_search(ctx: McpCaller, args: dict) -> dict:
    ix = kn.load_index(ctx.db, ctx.user)
    return {"results": kn.search(ix, ctx.user, args["query"], limit=int(args.get("limit") or 20))}


@mcp.tool("knowledge_article", title="Read an article", data_class="internal", min_level="viewer",
          description="One article as plain text: title, section, path, last edited, the text, and its child articles.",
          input_schema={"type": "object", "additionalProperties": False, "required": ["article_id"],
                        "properties": {"article_id": {"type": "string", "maxLength": 64,
                                                      "description": "From knowledge_search"}}})
def knowledge_article(ctx: McpCaller, args: dict) -> dict:
    a, ix, perm = _call(kn.get_article, ctx.db, ctx.user, args["article_id"])
    if a.trashed_at is not None:
        raise ToolError("in_trash", "The article is in the trash")
    return {"id": str(a.id), "title": a.title, "icon": a.icon, "section": kn.section_of(ix, ix.root_of(a)),
            "permission": perm, "path": " / ".join(x.title or "Untitled" for x in ix.ancestors(a)),
            "last_edited_at": a.last_edited_at.isoformat(), "last_edited_by": a.last_edited_by_name,
            "text": (a.body_text or "")[:60_000],
            "children": [{"id": str(c.id), "title": c.title} for c in ix.children.get(a.id, []) if c.trashed_at is None]}


@mcp.tool("learning_courses", title="Courses", data_class="internal", min_level="viewer",
          description="Courses the person can see: title, summary, level, published, number of contents, whether the "
                      "person is enrolled and their progress (n / total done).",
          input_schema={"type": "object", "additionalProperties": False, "properties": {}})
def learning_courses(ctx: McpCaller, args: dict) -> dict:
    out = lr.courses("all", ctx.user, ctx.db)["courses"]
    return {"courses": [{"id": c["id"], "title": c["title"], "summary": c["summary"], "level": c["level"],
                         "track": c["track"], "category": c["category_label"],
                         "published": c["published"], "contents": c["lessons"], "enrolled": c["enrolled"],
                         "progress": f"{c['done']} / {c['lessons']} done", "completed": c["completed"]} for c in out]}


@mcp.tool("learning_attendees", title="Course attendees", data_class="internal", min_level="manager",
          description="People enrolled in one course with their progress, points and completion date.",
          input_schema={"type": "object", "additionalProperties": False, "required": ["course_id"],
                        "properties": {"course_id": {"type": "string", "maxLength": 64, "description": "From learning_courses"}}})
def learning_attendees(ctx: McpCaller, args: dict) -> dict:
    return _call(lr.attendees, args["course_id"], ctx.user, ctx.db)


router = mcp.router(caller=mcp_caller)
