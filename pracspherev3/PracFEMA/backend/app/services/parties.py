"""Party snapshots (INT-HUB-01..04). This app never creates or owns parties: it keeps `party_id` plus a display
snapshot from PracHub, refreshed when older than 24 hours and on PracHub's party events."""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Iterable

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import hub_client
from ..database import utcnow
from ..deps import err
from . import dates
from ..models import PARTY_COLUMNS, PartySnapshot

STALE = timedelta(hours=24)
COMPANY_KIND = {"private_limited": "private", "opc": "private", "public_unlisted": "public", "public_listed": "public",
                "section_8": "private", "nidhi": "public", "producer": "private", "government": "public", "unlimited": "private"}


def attributes(p: dict[str, Any]) -> dict[str, Any]:
    """INT-HUB-04: the company facts the rules use. Missing facts stay missing ("unknown", never a default)."""
    sub = p.get("sub_type") or ""
    extra: dict[str, Any] = dict(p.get("attributes") or {})
    for r in p.get("roles") or []:
        if isinstance(r, dict) and r.get("role") == "client":
            extra.update(r.get("attributes") or {})
    out: dict[str, Any] = {"entity_type": p.get("entity_type") or "", "sub_type": sub,
                           "incorporation_date": p.get("date_of_birth_or_incorporation")}
    if p.get("entity_type") == "company":
        out["company_kind"] = COMPANY_KIND.get(sub)
        out["listed"] = True if sub == "public_listed" else (False if sub else None)
        out["is_opc"], out["is_section8"] = sub == "opc", sub == "section_8"
    for k in ("company_class", "paid_up_capital", "borrowings", "is_small_company", "is_banking", "is_insurance",
              "is_subsidiary_of_public"):
        if k in extra:
            out[k] = extra[k]
    return out


def _store(db: Session, tenant: str, p: dict[str, Any]) -> PartySnapshot:
    snap = hub_client.snapshot(p)
    row = db.get(PartySnapshot, snap["party_id"]) or PartySnapshot(party_id=snap["party_id"])
    row.tenant_id, row.name, row.entity_type = tenant, snap["name"][:300], snap["entity_type"][:40]
    row.primary_ident, row.attrs, row.refreshed_at = str(snap["primary_identifier"])[:64], attributes(p), utcnow()
    row.merged_into = str(p["merged_into_id"]) if p.get("merged_into_id") else None
    db.add(row)
    return row


def require(db: Session, tenant: str, party_id: str, token: str | None) -> PartySnapshot:
    """A party for a write: 422 if PracHub does not know it, 503 `hub_unavailable` if PracHub is down. A merged party is
    replaced by its survivor."""
    pid = str(party_id or "").strip()
    if not pid:
        raise err(422, "party_required", "Choose a party")
    try:
        p = hub_client.get_party(pid, token=token)
        if p and p.get("merged_into_id"):
            p = hub_client.get_party(str(p["merged_into_id"]), token=token) or p
    except hub_client.HubUnavailable:
        cached = db.get(PartySnapshot, pid)
        if cached is not None and cached.tenant_id == tenant:
            return cached  # known party: keep working on the snapshot while PracHub is down
        raise err(503, "hub_unavailable", "PracHub (party master) is unreachable")
    if p is None:
        raise err(422, "unknown_party", "Party not found in PracHub")
    return _store(db, tenant, p)


def refresh_if_stale(db: Session, tenant: str, party_id: str, token: str | None) -> PartySnapshot | None:
    row = db.get(PartySnapshot, party_id)
    if row is not None and utcnow() - row.refreshed_at < STALE:
        return row
    try:
        p = hub_client.get_party(party_id, token=token)
    except hub_client.HubUnavailable:
        return row
    return _store(db, tenant, p) if p else row


def names(db: Session, ids: Iterable[str | None]) -> dict[str, dict]:
    keys = {str(i) for i in ids if i}
    if not keys:
        return {}
    return {r.party_id: {"party_id": r.party_id, "name": r.name, "entity_type": r.entity_type, "primary_identifier": r.primary_ident}
            for r in db.scalars(select(PartySnapshot).where(PartySnapshot.party_id.in_(keys))).all()}


def label(snaps: dict[str, dict], pid: str | None) -> dict | None:
    if not pid:
        return None
    snap = snaps.get(str(pid))
    if not snap:
        return {"party_id": str(pid), "name": "(unknown party)", "entity_type": "", "primary_identifier": ""}
    ident = snap.get("primary_identifier") or ""
    if dates.PAN_RE.fullmatch(ident):  # a PAN never leaves the API unmasked (SEC-05)
        snap = {**snap, "primary_identifier": dates.mask_pan(ident[-4:])}
    return snap


def repoint(db: Session, tenant: str, merged_id: str, survivor_id: str) -> int:
    """INT-HUB-03: one transaction re-points every party column from the merged id to the survivor."""
    n = 0
    for model, col in PARTY_COLUMNS:
        res = db.execute(update(model).where(getattr(model, col) == merged_id, model.tenant_id == tenant)
                         .values({col: survivor_id}).execution_options(synchronize_session=False))
        n += res.rowcount or 0
    snap = db.get(PartySnapshot, merged_id)
    if snap is not None:
        snap.merged_into = survivor_id
    return n


def create_in_hub(body: dict[str, Any], token: str | None) -> dict[str, Any]:
    """INT-HUB-02: parties are created only in PracHub. PracHub down -> 503 and nothing is stored here (AC-25)."""
    try:
        with hub_client._client() as c:
            r = c.post("/api/parties", json=body, headers=hub_client._headers(token))
    except httpx.HTTPError:
        raise err(503, "hub_unavailable", "PracHub (party master) is unreachable; the party was not created")
    if r.status_code == 409:
        d = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else None
        raise err(409, (d or {}).get("code", "possible_duplicate") if isinstance(d, dict) else "possible_duplicate",
                  "PracHub found possible duplicates", candidates=(d or {}).get("candidates", []) if isinstance(d, dict) else [])
    if r.status_code >= 500:
        raise err(503, "hub_unavailable", "PracHub could not create the party")
    if r.status_code >= 400:
        d = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else None
        raise err(r.status_code, d.get("code", "hub_rejected") if isinstance(d, dict) else "hub_rejected",
                  d.get("message", "PracHub refused the party") if isinstance(d, dict) else str(d or "PracHub refused the party"))
    return r.json()
