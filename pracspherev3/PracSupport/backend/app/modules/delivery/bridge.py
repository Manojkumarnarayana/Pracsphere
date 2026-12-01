"""Support ↔ Delivery bridge (DB04).

One validated relation — ``item_links`` — connects requester-facing
support records (the incident family: INC / BUG / CHG, plus problem
records) to engineering work items. Support tickets and work items
stay deliberately separate entities: engineering completion never
resolves the customer-facing ticket.

Everything here runs on tenant-scoped collections (records,
delivery_items, item_links are all in TENANT_SCOPED_COLLECTIONS), so
a link can never cross tenants: lookups in tenant A simply cannot see
tenant B's records.
"""

from typing import Any

from fastapi import HTTPException

from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.devops import deployments
from app.db.tables.delivery import delivery_items, item_links
from app.db.tables.problem_mi import problems
from app.db.tables.records import records
from app.db.tables.support_ops import attachments_find, portal_attachments
from app.modules.delivery.schema import WorkItemCreate
from app.platform.records.repository import find_doc


# The support entities that may be referenced by a link, and the
# number prefix each one mints. itsm_record_type is a closed
# vocabulary — never free text.
SUPPORTED_ITSM_RECORD_TYPES: dict[str, str] = {
    "incident": "INC",
    "bug": "BUG",
    "change": "CHG",
    "problem": "PRB",
}

# Ticket request_type → sensible engineering defaults. CHG maps to a
# story with an "implements" relationship, matching how the
# Implementation Brief flow plans change work into the backlog; INC
# handoffs default to relates_to because a task may only investigate.
HANDOFF_DEFAULTS: dict[str, tuple[str, str]] = {
    "bug": ("bug", "fixes"),
    "incident": ("task", "relates_to"),
    "change": ("story", "implements"),
}

# Ticket priority (P1-P4 int) → work-item priority vocabulary.
TICKET_PRIORITY_MAP: dict[int, str] = {
    1: "highest",
    2: "high",
    3: "medium",
    4: "low",
}

OPEN_ITEM_STATUSES = (
    "backlog",
    "todo",
    "in_progress",
    "in_review",
    "in_qa",
    "qa_failed",
    "blocked",
)


async def resolve_support_record(
    itsm_record_type: str,
    itsm_record_number: str,
) -> dict[str, Any]:
    """Resolve and validate the support side of a link.

    400 for an unsupported type or a number whose prefix disagrees
    with the claimed type; 404 when the (tenant-scoped) record does
    not exist.
    """

    prefix = SUPPORTED_ITSM_RECORD_TYPES.get(itsm_record_type)

    if prefix is None:
        supported = ", ".join(sorted(SUPPORTED_ITSM_RECORD_TYPES))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported ITSM record type "
                f"{itsm_record_type!r}; supported: {supported}"
            ),
        )

    number = (itsm_record_number or "").strip()

    if not number.startswith(prefix):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Record number {number!r} does not match record type "
                f"{itsm_record_type!r} (expected a {prefix}… number)"
            ),
        )

    if itsm_record_type == "problem":
        record = await q.get(await current_pg(), problems, problems.c.number == number)
    else:
        # INC / BUG / CHG share the incident record family and are
        # told apart by request_type.
        record = await find_doc(
            records.c.record_type == "incident",
            records.c.request_type == itsm_record_type,
            records.c.number == number,
        )


    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Support record {number} not found",
        )

    return record


def derive_engineering_status(items: list[dict[str, Any]]) -> str:
    """Deterministic aggregate over the linked work items.

    Precedence: blocked > qa_failed > in_progress > in_review >
    in_qa > queued > done > none. States needing engineering action
    outrank waiting states; qa_failed sits right after blocked
    because failed verification demands direct rework (DB10).
    Cancelled items carry no engineering signal and are ignored
    entirely; "queued" covers backlog/todo.
    """

    statuses = {
        item.get("status")
        for item in items
        if item.get("status") != "cancelled"
    }

    if "blocked" in statuses:
        return "blocked"
    if "qa_failed" in statuses:
        return "qa_failed"
    if "in_progress" in statuses:
        return "in_progress"
    if "in_review" in statuses:
        return "in_review"
    if "in_qa" in statuses:
        return "in_qa"
    if statuses & {"backlog", "todo"}:
        return "queued"
    if "done" in statuses:
        return "done"
    return "none"


def engineering_item_view(
    item: dict[str, Any],
    link: dict[str, Any],
) -> dict[str, Any]:
    """The agent-safe projection of a linked work item: progress
    facts only — never repository/pipeline/credential material."""

    return {
        "key": item["key"],
        "item_type": item.get("item_type"),
        "summary": item.get("summary"),
        "status": item.get("status"),
        "priority": item.get("priority"),
        "assignee_user_id": item.get("assignee_user_id"),
        "project_key": item.get("project_key"),
        "sprint_key": item.get("sprint_key"),
        "link_type": link.get("link_type"),
        "updated_at": item.get("updated_at"),
    }


async def latest_deployment_view(
    work_item_key: str,
) -> dict[str, Any] | None:
    """Safe operational outcome of the newest deployment that traces
    to this work item (via delivery_keys) — environment, status and
    version only. Never commands, secrets or approval discussion."""

    document = await q.get(
        await current_pg(),
        deployments,
        deployments.c.delivery_keys.contains([work_item_key]),
        order_by=deployments.c.created_at.desc(),
    )

    if document is None:
        return None

    return {
        "number": document.get("number"),
        "environment_key": document.get("environment_key"),
        "status": document.get("status"),
        "release_version": document.get("release_version"),
        "completed_at": document.get("completed_at"),
    }


async def engineering_summary_for_record(
    record_number: str,
) -> dict[str, Any]:
    """All engineering work linked to one support record, plus the
    derived aggregate status. item_links is the single source of the
    relation — both directions query the same collection. Each item
    carries its latest deployment outcome (DB09) so agents and
    problem owners see where a fix landed without entering the
    DevOps workspace."""

    pg = await current_pg()

    links = await q.find(
        pg,
        item_links,
        item_links.c.itsm_record_number == record_number,
        order_by=item_links.c.created_at.desc(),
        limit=100,
    )

    items: list[dict[str, Any]] = []

    for link in links:
        item = await q.get(
            pg,
            delivery_items,
            delivery_items.c.key == link["work_item_key"],
        )

        if item is not None:
            view = engineering_item_view(item, link)
            view["latest_deployment"] = await latest_deployment_view(
                item["key"]
            )
            items.append(view)

    return {
        "status": derive_engineering_status(items),
        "items": items,
    }


def support_record_view(record: dict[str, Any]) -> dict[str, Any]:
    """Developer-safe projection of a support record: enough context
    to execute the engineering work, nothing operational. Internal
    agent notes, escalation history, SLA internals, customer
    organisation identifiers and custom fields stay out."""

    requester = record.get("caller")

    return {
        "number": record.get("number"),
        "request_type": record.get("request_type") or "problem",
        "short_description": (
            record.get("short_description") or record.get("title")
        ),
        "description": record.get("description"),
        "state": record.get("state"),
        "priority": record.get("priority"),
        "requester_name": requester,
        "sla_status": record.get("sla_status"),
        "created_at": record.get("created_at"),
        "updated_at": record.get("updated_at"),
    }


async def linked_support_records_for_item(
    work_item_key: str,
) -> list[dict[str, Any]]:
    """work_item_key → linked support records (the reverse direction
    of engineering_summary_for_record, same relation)."""

    links = await q.find(
        await current_pg(),
        item_links,
        item_links.c.work_item_key == work_item_key,
        order_by=item_links.c.created_at.desc(),
        limit=100,
    )

    results: list[dict[str, Any]] = []

    for link in links:
        record_type = link.get("itsm_record_type")

        if record_type == "problem":
            record = await q.get(
                await current_pg(),
                problems,
                problems.c.number == link.get("itsm_record_number"),
            )
        elif record_type in SUPPORTED_ITSM_RECORD_TYPES:
            record = await find_doc(
                records.c.record_type == "incident",
                records.c.number == link.get("itsm_record_number"),
            )

        else:
            # Legacy free-text link from before validation existed —
            # surface the reference without pretending it resolves.
            record = None

        public_attachments: list[dict[str, Any]] = []

        if record is not None and record_type != "problem":
            # Requester-facing files only: developers see exactly what
            # the requester themselves shared, never agent-internal
            # evidence (DB06.24).
            attachment_documents = await attachments_find(
                await current_pg(),
                portal_attachments.c.record_number == link.get("itsm_record_number"),
                portal_attachments.c.visibility == "public",
                order_by=portal_attachments.c.uploaded_at.asc(),
                limit=50,
            )

            public_attachments = [
                {
                    "id": str(document["_id"]),
                    "filename": document.get("filename"),
                    "content_type": document.get("content_type"),
                    "size": document.get("size"),
                    "uploaded_at": document.get("uploaded_at"),
                }
                for document in attachment_documents
            ]

        results.append(
            {
                "link_type": link.get("link_type"),
                "itsm_record_type": record_type,
                "itsm_record_number": link.get("itsm_record_number"),
                "record": (
                    support_record_view(record)
                    if record is not None
                    else None
                ),
                "public_attachments": public_attachments,
            }
        )

    return results


def build_handoff_work_item(
    record: dict[str, Any],
    *,
    project_key: str,
    work_item_type: str | None,
    summary: str | None,
    assignee_user_id: str | None,
) -> tuple[WorkItemCreate, str]:
    """Map a support ticket onto a WorkItemCreate + default link type.

    Copies only requester-facing content (title, requester
    description) — never internal agent notes, requester identifiers
    or SLA internals. The ticket number rides in custom_fields as the
    engineering item's source reference.
    """

    request_type = record.get("request_type") or "incident"

    default_type, default_link = HANDOFF_DEFAULTS.get(
        request_type,
        HANDOFF_DEFAULTS["incident"],
    )

    item_type = work_item_type or default_type

    number = record["number"]
    ticket_summary = (
        summary
        or record.get("short_description")
        or f"Engineering work for {number}"
    )

    description_parts = [f"Engineering handoff from support record {number}."]
    requester_description = record.get("description")
    if requester_description:
        description_parts.append(str(requester_description))
    description = "\n\n".join(description_parts)[:20000]

    priority = TICKET_PRIORITY_MAP.get(
        record.get("priority") or 0,
        "medium",
    )

    payload = WorkItemCreate(
        project_key=project_key,
        item_type=item_type,  # type: ignore[arg-type]
        summary=ticket_summary[:300],
        description=description,
        status="todo",
        priority=priority,  # type: ignore[arg-type]
        assignee_user_id=assignee_user_id,
        custom_fields={
            "source": "support_handoff",
            "source_record_number": number,
            "source_request_type": request_type,
        },
    )

    return payload, default_link
