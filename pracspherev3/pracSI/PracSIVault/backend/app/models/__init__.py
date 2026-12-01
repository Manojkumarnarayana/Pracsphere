"""Import every model module here so Base.metadata (create_all, Alembic) sees all tables."""
from .core import AuditLog, OutboxEvent, User  # noqa: F401

# ---- app models below this line ----
from .vault import AgentRequest, ClientAssignment, ItemGrant, PiiToken, VaultItem  # noqa: F401,E402
