"""Import every model module here so Base.metadata (create_all, Alembic) sees all tables."""
from .core import AuditLog, OutboxEvent, User  # noqa: F401

# ---- app models below this line ----
from .draftdesk import (  # noqa: F401
    Category,
    Draft,
    DraftComment,
    DraftObligation,
    DraftParty,
    DraftSignatory,
    DraftReview,
    DraftShare,
    DraftVersion,
    ExportRecord,
    NumberingSequence,
    Notification,
    Template,
    TemplateVersion,
    TenantSettings,
    UserFavourite,
    UserRecentTemplate,
)
