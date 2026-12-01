"""Knowledge access and tree logic, shared by the web routes and the MCP tools.

Access is decided on the root of an article's tree (see models.knowledge). PracAuth levels cap it: a viewer can
only read; admins have no special right to someone's private tree (as in Odoo, private means private).
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import fail, tenant_of
from ..models import Article, ArticleMember, User
from ..vendor.pracauth_client import at_least

RANK = {None: 0, "none": 0, "read": 1, "write": 2}


@dataclass
class TreeIndex:
    """Every live (not template) article of the firm, loaded once per request; firm-sized data."""

    by_id: dict[uuid.UUID, Article]
    children: dict[uuid.UUID | None, list[Article]]
    members: dict[uuid.UUID, dict[str, str]]  # root id -> {user_id: permission}

    def root_of(self, a: Article) -> Article:
        seen = set()
        while a.parent_id is not None and a.parent_id in self.by_id and a.id not in seen:
            seen.add(a.id)
            a = self.by_id[a.parent_id]
        return a

    def descendants(self, a: Article) -> list[Article]:
        out, stack = [], list(self.children.get(a.id, []))
        while stack:
            c = stack.pop()
            out.append(c)
            stack.extend(self.children.get(c.id, []))
        return out

    def ancestors(self, a: Article) -> list[Article]:
        out = []
        while a.parent_id is not None and a.parent_id in self.by_id:
            a = self.by_id[a.parent_id]
            out.append(a)
        return list(reversed(out))


def load_index(db: Session, user: User, *, include_trashed: bool = True) -> TreeIndex:
    q = select(Article).where(Article.tenant_id == tenant_of(user), Article.is_template.is_(False))
    rows = list(db.scalars(q))
    by_id = {a.id: a for a in rows}
    children: dict[uuid.UUID | None, list[Article]] = defaultdict(list)
    for a in rows:
        if include_trashed or a.trashed_at is None:
            children[a.parent_id].append(a)
    for lst in children.values():
        lst.sort(key=lambda x: (x.sequence, x.created_at))
    members: dict[uuid.UUID, dict[str, str]] = defaultdict(dict)
    if rows:
        for m in db.scalars(select(ArticleMember).where(ArticleMember.article_id.in_([a.id for a in rows if a.parent_id is None]))):
            members[m.article_id][m.user_id] = m.permission
    return TreeIndex(by_id, children, members)


def root_permission(ix: TreeIndex, root: Article, user: User) -> str | None:
    if root.owner_id == user.pracauth_user_id:
        perm = "write"
    else:
        member = ix.members.get(root.id, {}).get(user.pracauth_user_id)
        general = root.general_access if root.general_access in ("read", "write") else None
        perm = max([member, general], key=lambda p: RANK.get(p, 0))
        if perm == "none":
            perm = None
    if perm == "write" and not at_least(user.level, "member"):
        perm = "read"  # viewers read only
    return perm


def permission(ix: TreeIndex, a: Article, user: User) -> str | None:
    return root_permission(ix, ix.root_of(a), user)


def section_of(ix: TreeIndex, root: Article) -> str:
    if root.general_access in ("read", "write"):
        return "workspace"
    others = [u for u in ix.members.get(root.id, {}) if u != root.owner_id]
    return "shared" if others else "private"


def get_article(db: Session, user: User, article_id: str | uuid.UUID, *, need: str = "read",
                ix: TreeIndex | None = None) -> tuple[Article, TreeIndex, str]:
    try:
        aid = uuid.UUID(str(article_id))
    except ValueError:
        raise fail(404, "not_found", "Article not found")
    ix = ix or load_index(db, user)
    a = ix.by_id.get(aid)
    perm = permission(ix, a, user) if a is not None else None
    if a is None or perm is None:
        raise fail(404, "not_found", "Article not found")
    if RANK[perm] < RANK[need]:
        raise fail(403, "read_only", "You can read this article but not change it")
    return a, ix, perm


def visible(ix: TreeIndex, user: User, *, trashed: bool = False) -> list[tuple[Article, str, str]]:
    """(article, permission, section) for every article the person can open; live ones or trashed ones."""
    out = []
    for a in ix.by_id.values():
        if (a.trashed_at is not None) != trashed:
            continue
        root = ix.root_of(a)
        perm = root_permission(ix, root, user)
        if perm:
            out.append((a, perm, section_of(ix, root)))
    return out


def snippet(text: str, q: str, width: int = 160) -> str:
    low, i = text.lower(), text.lower().find(q.lower())
    if i < 0:
        return text[:width]
    start = max(0, i - width // 3)
    return ("..." if start else "") + text[start:start + width].replace("\n", " ") + ("..." if start + width < len(text) else "")


def search(ix: TreeIndex, user: User, q: str, limit: int = 30) -> list[dict]:
    q = (q or "").strip()
    if not q:
        return []
    terms = [t for t in q.lower().split() if t]
    hits = []
    for a, perm, section in visible(ix, user):
        title, body = (a.title or "").lower(), (a.body_text or "").lower()
        if all(t in title or t in body for t in terms):
            score = sum(3 if t in title else 1 for t in terms) + (5 if q.lower() == title else 0)
            hits.append((score, a, section))
    hits.sort(key=lambda h: (-h[0], -(h[1].last_edited_at.timestamp())))
    return [{"id": str(a.id), "title": a.title or "Untitled", "icon": a.icon, "section": section,
             "path": " / ".join((x.title or "Untitled") for x in ix.ancestors(a)),
             "snippet": snippet(a.body_text or "", terms[0])} for _, a, section in hits[:limit]]
