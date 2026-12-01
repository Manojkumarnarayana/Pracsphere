import re

from sqlalchemy import or_

from app.db import query as q
from app.db.base import metadata
from app.db.engine import current_pg
from app.db.tables.devops import change_records
from app.db.tables.delivery import delivery_items
from app.db.tables.knowledge import knowledge_articles
from app.db.tables.problem_mi import configuration_items
from app.db.tables.requests import customer_organizations
from app.db.tables.records import records
from app.modules.devops.service import serialize
from app.platform.records.repository import find_docs


# Sources already on PostgreSQL (docs/POSTGRES-MIGRATION.md); the other sources are not searched.
PG_SOURCES = {
    "change_records": change_records,
    "configuration_items": configuration_items,
    "customer_organizations": customer_organizations,
    "delivery_items": delivery_items,
    "knowledge_articles": knowledge_articles,
    "records": records,
}


def _contains_any(table, fields: list[str], text: str):
    """Case-insensitive "contains" on any of the fields (a regex-escaped, case-insensitive search)."""
    pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    exprs = []
    for name in fields:
        column = q.field(table, name)
        if name not in table.c:
            column = column.astext
        exprs.append(column.ilike(pattern, escape="\\"))
    return or_(*exprs)


# Each source carries the domain permissions that may see it.
# search.read alone opens the search box, never a domain: results are
# permission-aware (DB11.33) so an internal persona only finds what
# its own workspace could open anyway. All collections here are
# tenant-scoped, so results can never cross the active tenant.
SEARCH_SOURCES = [
    ("records", "records", "record", ["number", "key"], ["short_description", "title", "name"], ["description", "state", "status"], "/support/requests/", ("support.read", "incidents.read")),
    ("delivery_items", "delivery", "delivery_item", ["key"], ["summary", "title", "name"], ["description", "status", "priority"], "/work/", ("delivery.read",)),
    ("configuration_items", "cmdb", "configuration_item", ["key"], ["name", "key"], ["ci_class", "environment", "status"], "/cmdb/cis", ("cmdb.read",)),
    ("knowledge_articles", "knowledge", "knowledge_article", ["number", "key"], ["title", "name", "short_description"], ["summary", "body", "state"], "/knowledge", ("knowledge.read",)),
    ("runbooks", "runbooks", "runbook", ["key", "number"], ["name", "title"], ["description", "summary"], "/automation/runbooks", ("runbooks.read", "operations.read")),
    ("change_records", "changes", "change", ["number"], ["short_description", "title", "number"], ["description", "state", "risk"], "/changes/", ("changes.read", "devops.read")),
    ("security_incidents", "security", "security_incident", ["number"], ["title", "number"], ["description", "severity", "state"], "/security/incidents", ("secops.read",)),
    ("customer_organizations", "customers", "customer", ["code", "key"], ["name", "code"], ["service_tier", "status"], "/customers", ("customers.read",)),
]


# The compact, presentation-safe slice of a matched document. Full
# documents used to ride along in ``metadata`` — for records that
# included internal notes and requester identifiers; nothing in the
# search UI ever consumed them.
_SAFE_METADATA_FIELDS = (
    "number",
    "key",
    "state",
    "status",
    "priority",
    "request_type",
    "item_type",
    "risk",
    "severity",
    "updated_at",
)


COMMANDS = [
    {"key": "new-incident", "label": "Create Incident", "description": "Open incident creation", "route": "/incidents/new", "keywords": ["incident", "new", "ticket"]},
    {"key": "agent-workspace", "label": "Agent Workspace", "description": "Open support workspace", "route": "/support/agent-workspace", "keywords": ["agent", "support"]},
    {"key": "automation-studio", "label": "Automation Studio", "description": "Open workflows and rules", "route": "/automation/studio", "keywords": ["automation", "workflow"]},
    {"key": "integration-hub", "label": "Integration Hub", "description": "Open integrations and webhooks", "route": "/integrations", "keywords": ["integration", "webhook"]},
    {"key": "ai-copilot", "label": "AI Copilot", "description": "Open enterprise copilot", "route": "/ai/copilot", "keywords": ["ai", "copilot", "assistant"]},
    {"key": "ai-governance", "label": "AI Governance", "description": "Open models and evaluations", "route": "/ai/governance", "keywords": ["ai", "models", "governance"]},
    {"key": "cmdb-topology", "label": "CMDB Topology", "description": "Open service topology", "route": "/cmdb/topology", "keywords": ["cmdb", "topology"]},
]


def _first(document: dict, fields: list[str]):
    for field in fields:
        value = document.get(field)
        if value is not None and str(value).strip():
            return str(value)
    return None


def _tokens(value: str):
    return {
        token for token in re.split(r"[^a-zA-Z0-9_-]+", value.lower())
        if token
    }


def _score(query: str, values: list[str]):
    q = query.lower().strip()
    q_tokens = _tokens(q)
    score = 0.0
    for index, value in enumerate(values):
        lower = value.lower()
        if lower == q:
            score += 100
        if lower.startswith(q):
            score += 55
        if q in lower:
            score += 35
        score += len(q_tokens & _tokens(lower)) * (16 if index == 0 else 8)
    return score


async def global_search(
    query: str,
    limit: int = 30,
    *,
    permissions: list[str] | None = None,
):
    query = query.strip()
    if not query:
        return []

    granted = set(permissions or [])
    is_admin = "*" in granted

    regex = re.escape(query)
    results = []

    for collection_name, source_name, kind, key_fields, title_fields, subtitle_fields, route_prefix, required in SEARCH_SOURCES:
        if not is_admin and not granted.intersection(required):
            continue

        fields = list(dict.fromkeys(key_fields + title_fields + subtitle_fields))
        table = PG_SOURCES.get(collection_name, metadata.tables.get(collection_name))

        if table is records:  # records go through their repository (tenant field encryption)
            documents = await find_docs(
                _contains_any(table, fields, query),
                limit=max(limit, 20),
            )
        elif table is not None:
            documents = await q.find(
                await current_pg(),
                table,
                _contains_any(table, fields, query),
                limit=max(limit, 20),
            )
        else:
            documents = []

        for document in documents:
            key = _first(document, key_fields) or str(document["_id"])
            title = _first(document, title_fields) or key
            subtitle = _first(document, subtitle_fields)
            score = _score(query, [title, key, subtitle or ""])

            route = None
            if route_prefix:
                route = route_prefix + key if route_prefix.endswith("/") else route_prefix

            full = serialize(document) or {}

            results.append({
                "source": source_name,
                "kind": kind,
                "key": key,
                "title": title,
                "subtitle": subtitle,
                "route": route,
                "score": score,
                "metadata": {
                    field: full[field]
                    for field in _SAFE_METADATA_FIELDS
                    if full.get(field) is not None
                },
            })

    results.sort(key=lambda item: (-item["score"], item["title"].lower()))
    return results[:limit]


async def ensure_global_search_setup() -> None:
    # Agents get global search and the command palette; employees
    # keep the portal-side search which never calls this API.
    from app.modules.identity.repository import add_role_permissions

    await add_role_permissions("service_agent", ["search.read"])


def command_search(query: str):
    query = query.strip().lower()
    if not query:
        return COMMANDS

    ranked = []
    for command in COMMANDS:
        score = _score(
            query,
            [
                command["label"],
                command.get("description", ""),
                " ".join(command.get("keywords", [])),
            ],
        )
        if score > 0:
            ranked.append((score, command))

    ranked.sort(key=lambda item: (-item[0], item[1]["label"]))
    return [item[1] for item in ranked]