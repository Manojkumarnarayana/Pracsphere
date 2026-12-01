"""Ticket <-> PracWorkOS job links (gap1 P1-05; PLATFORM-CONTRACTS.md "Support ticket <-> job link (P1-05)").

PracSupport owns the ticket, PracWorkOS owns the job. A link stores the job id and a snapshot of the job (reference,
title, status, URL, checklist done/total) as PracWorkOS last answered; PracWorkOS stores the ticket's number, title,
status and URL. Neither side changes the other's record or moves its status.

Outbound calls (``PRACWORKOS_URL``, ``PRACWORKOS_SERVICE_KEY`` with scope ``support`` at PracWorkOS, ``X-Prac-Tenant`` =
``PRACSPHERE_TENANT_ID``):

- ``PUT /api/int/support-links/{ticket_number}``   link / push the ticket's current status; answers the job summary
- ``DELETE /api/int/support-links/{ticket_number}?job_id=``

When PracWorkOS is not configured or does not answer, the link keeps its last snapshot and says so
(``sync_status`` ``not_configured`` / ``unreachable``); nothing is faked. ``resync_due`` re-pushes links whose snapshot is
older than ``RESYNC_AFTER`` (run from the 60 s worker pass, per tenant).
"""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.core.config import get_settings
from app.db import query as q
from app.db.base import utcnow
from app.db.engine import current_pg
from app.db.tables.workos_link import ticket_job_links as L

logger = logging.getLogger("pracsupport.workos_link")

TIMEOUT_S = 5.0
RESYNC_AFTER = timedelta(minutes=15)
RESYNC_BATCH = 25
_transport: httpx.AsyncBaseTransport | None = None


class JobNotFound(LookupError):
    """PracWorkOS has no job with this id in the firm."""


class WorkosUnavailable(RuntimeError):
    """PracWorkOS is not configured or did not answer; ``status`` is not_configured | unreachable."""

    def __init__(self, status: str, message: str):
        super().__init__(message)
        self.status = status


def set_transport(t: httpx.AsyncBaseTransport | None) -> None:
    """Tests route PracWorkOS calls to an in-process fake."""
    global _transport
    _transport = t


def configured() -> bool:
    s = get_settings()
    return bool((s.pracworkos_url or "").strip() and (s.pracworkos_service_key or "").strip())


def ticket_url(number: str) -> str | None:
    base = (get_settings().pracsupport_public_web_url or "").strip().rstrip("/")
    return f"{base}/support/requests/{number}" if base else None


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=UTC)).isoformat()
    return str(value)


def ticket_payload(record: dict[str, Any], job_id: str) -> dict[str, Any]:
    return {
        "job_id": job_id,
        "ticket_title": str(record.get("short_description") or "")[:300],
        "ticket_status": str(record.get("state") or "")[:40],
        "ticket_url": ticket_url(record["number"]),
        "ticket_updated_at": _iso(record.get("updated_at")),
    }


def _headers() -> dict[str, str]:
    s = get_settings()
    h = {"X-Prac-Service-Key": s.pracworkos_service_key.strip()}
    if (s.pracsphere_tenant_id or "").strip():
        h["X-Prac-Tenant"] = s.pracsphere_tenant_id.strip()
    return h


def _url(path: str) -> str:
    return get_settings().pracworkos_url.strip().rstrip("/") + path


async def push(record: dict[str, Any], job_id: str) -> dict[str, Any]:
    """PUT the ticket on the job at PracWorkOS; returns the job summary. Raises JobNotFound / WorkosUnavailable."""
    if not configured():
        raise WorkosUnavailable("not_configured", "PracWorkOS is not configured (PRACWORKOS_URL / PRACWORKOS_SERVICE_KEY)")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=_transport) as client:
            r = await client.put(_url(f"/api/int/support-links/{record['number']}"), json=ticket_payload(record, job_id),
                                 headers=_headers())
    except httpx.HTTPError as e:
        raise WorkosUnavailable("unreachable", f"PracWorkOS did not answer: {type(e).__name__}") from None
    if r.status_code == 404:
        raise JobNotFound(job_id)
    if r.status_code not in (200, 201):
        raise WorkosUnavailable("unreachable", f"PracWorkOS answered HTTP {r.status_code}")
    try:
        data = r.json()
    except ValueError:
        raise WorkosUnavailable("unreachable", "PracWorkOS answered without JSON") from None
    return data if isinstance(data, dict) else {}


async def unlink_remote(number: str, job_id: str) -> str:
    """DELETE at PracWorkOS; returns the sync outcome (ok / not_configured / unreachable). Never raises."""
    if not configured():
        return "not_configured"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=_transport) as client:
            r = await client.delete(_url(f"/api/int/support-links/{number}"), params={"job_id": job_id},
                                    headers=_headers())
        return "ok" if r.status_code in (200, 204, 404) else "unreachable"
    except httpx.HTTPError:
        return "unreachable"


def _snapshot(summary: dict[str, Any]) -> dict[str, Any]:
    checklist = summary.get("checklist") or {}
    return {
        "job_reference": str(summary.get("reference_code") or "")[:80] or None,
        "job_title": str(summary.get("title") or "")[:300] or None,
        "job_status": str(summary.get("status") or "")[:40] or None,
        "job_url": str(summary.get("url") or "")[:500] or None,
        "checklist_done": int(checklist.get("done") or 0),
        "checklist_total": int(checklist.get("total") or 0),
        "job_checked_at": utcnow(),
        "sync_status": "ok",
        "sync_error": None,
    }


def link_view(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "job_id": doc["job_id"],
        "job_reference": doc.get("job_reference"),
        "job_title": doc.get("job_title"),
        "job_status": doc.get("job_status"),
        "job_url": doc.get("job_url"),
        "checklist": {"done": doc.get("checklist_done") or 0, "total": doc.get("checklist_total") or 0},
        "checked_at": doc.get("job_checked_at"),
        "sync_status": doc.get("sync_status") or "ok",
        "sync_error": doc.get("sync_error"),
        "linked_by": doc.get("linked_by"),
        "linked_at": doc.get("linked_at"),
    }


async def links_for(number: str) -> list[dict[str, Any]]:
    return await q.find((await current_pg()), L, L.c.ticket_number == number, order_by=[L.c.linked_at, L.c.id])


async def create_link(record: dict[str, Any], job_id: str, actor_id: str) -> dict[str, Any]:
    """Link the ticket to a job. PracWorkOS must confirm the job (404 -> JobNotFound); when it cannot be reached the
    link is not created (WorkosUnavailable): a link is only stored for a job PracWorkOS has confirmed."""
    summary = await push(record, job_id)
    pg = (await current_pg())
    doc = await q.upsert(pg, L, match={"ticket_number": record["number"], "job_id": job_id},
                         set_=_snapshot(summary), set_on_insert={"linked_by": actor_id, "linked_at": utcnow()})
    return doc


async def refresh(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Push the ticket's status to every linked job and store each job's answer (or why it could not be read)."""
    pg = (await current_pg())
    out = []
    for doc in await links_for(record["number"]):
        out.append(await _refresh_one(pg, record, doc))
    return out


async def _refresh_one(pg: Any, record: dict[str, Any], doc: dict[str, Any]) -> dict[str, Any]:
    try:
        changes = _snapshot(await push(record, doc["job_id"]))
    except JobNotFound:
        changes = {"sync_status": "job_not_found", "sync_error": "PracWorkOS no longer has this job", "job_checked_at": utcnow()}
    except WorkosUnavailable as e:
        # Keep the last snapshot; say why it is not fresh. job_checked_at moves on so the worker backs off.
        changes = {"sync_status": e.status, "sync_error": str(e)[:300], "job_checked_at": utcnow()}
    updated = await q.update_one(pg, L, L.c.id == doc["_id"], set_=changes)
    return updated or {**doc, **changes}


async def remove_link(number: str, job_id: str) -> tuple[int, str]:
    removed = await q.delete((await current_pg()), L, L.c.ticket_number == number, L.c.job_id == job_id)
    remote = await unlink_remote(number, job_id) if removed else "ok"
    return removed, remote


async def resync_due(now: datetime | None = None) -> int:
    """Worker pass (current tenant): re-push links whose snapshot is older than RESYNC_AFTER. Returns how many."""
    if not configured():
        return 0
    from app.db.tables.records import records as R

    pg = (await current_pg())
    cutoff = (now or utcnow()) - RESYNC_AFTER
    due = await q.find(pg, L, (L.c.job_checked_at.is_(None)) | (L.c.job_checked_at < cutoff),
                       order_by=[L.c.job_checked_at.asc().nulls_first()], limit=RESYNC_BATCH)
    n = 0
    for doc in due:
        record = await q.get(pg, R, R.c.number == doc["ticket_number"])
        if record is None:
            continue
        await _refresh_one(pg, record, doc)
        n += 1
    return n
