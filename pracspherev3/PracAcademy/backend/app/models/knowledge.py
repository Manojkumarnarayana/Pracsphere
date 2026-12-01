"""Knowledge tables (Odoo Knowledge model): a tree of articles per firm, sharing on the top article, favourites,
versions and attached files.

Access is set on the top (root) article of a tree and inherited by every article under it:
* ``general_access`` ``read`` / ``write``: the tree is in the firm's **Workspace**;
* ``none`` with invited members: **Shared**; ``none`` and no members: **Private** (the owner only).
The owner of the root always has write access. Articles in the trash keep their place so they can be restored.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base, utcnow
from .base import Timestamps, UTCDateTime, UUIDPk


class Article(UUIDPk, Timestamps, Base):
    __tablename__ = "articles"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("articles.id", ondelete="CASCADE"), nullable=True,
                                                        index=True)
    owner_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)  # PracAuth user id of the creator
    owner_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    icon: Mapped[str] = mapped_column(String(16), default="", nullable=False)  # one emoji, or empty
    cover: Mapped[str] = mapped_column(String(40), default="", nullable=False)  # cover preset key, or empty
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)  # sanitised HTML (html_clean)
    body_text: Mapped[str] = mapped_column(Text, default="", nullable=False)  # plain text, for search
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    general_access: Mapped[str] = mapped_column(String(8), default="none", nullable=False)  # root only: none|read|write
    full_width: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    template_category: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    template_description: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    trashed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    trashed_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    last_edited_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    last_edited_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # Standard operating procedure: an owner who keeps it current and the next review date. Marking it reviewed keeps
    # a version (version history) and sets the next date.
    doc_type: Mapped[str] = mapped_column(String(16), default="", nullable=False)  # "" | sop
    review_owner_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    review_owner_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    next_review_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_reviewed_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)

    __table_args__ = (Index("ix_articles_tenant_parent", "tenant_id", "parent_id"),)


class ArticleMember(UUIDPk, Base):
    """A person invited to a root article (Share panel). Children inherit it."""

    __tablename__ = "article_members"
    article_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False,
                                                  index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)  # PracAuth user id
    user_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    permission: Mapped[str] = mapped_column(String(8), default="read", nullable=False)  # read|write

    __table_args__ = (UniqueConstraint("article_id", "user_id", name="uq_article_member"),)


class ArticleFavorite(UUIDPk, Base):
    __tablename__ = "article_favorites"
    article_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False,
                                                  index=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("article_id", "user_id", name="uq_article_favorite"),)


class ArticleVersion(UUIDPk, Base):
    """Snapshot of an article's title and body (Version history). Kept on save when the last one is older than
    ``version_gap_minutes`` or by someone else, and before every restore."""

    __tablename__ = "article_versions"
    article_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("articles.id", ondelete="CASCADE"), nullable=False,
                                                  index=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    by_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class StoredFile(UUIDPk, Base):
    """A file attached to an article (the /file box) or uploaded to a course (document, image, video). Bodies are in
    the database, capped at ``max_file_mb`` (``max_video_mb`` for a course video), so the nightly database backup covers
    them."""

    __tablename__ = "stored_files"
    tenant_id: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    owner_kind: Mapped[str] = mapped_column(String(16), nullable=False)  # article|course|submission|subdraft
    owner_ref: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # article/course/submission id; subdraft: lesson id
    # (subdraft: a learner's upload not yet submitted; uploaded_by_id says whose)
    uploaded_by_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream", nullable=False)
    size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    meta: Mapped[dict] = mapped_column("metadata", JSON, default=dict, nullable=False)
