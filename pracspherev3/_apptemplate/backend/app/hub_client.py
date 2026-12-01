"""Client for the PracHub party master (PLATFORM-CONTRACTS.md, contract 1).

Apps never create or copy parties locally. They store `party_id` plus a small display snapshot taken from here.
Calls carry the signed-in user's PracAuth token when there is one (Hub applies its own access rules), otherwise the
app's service key.
"""
from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException

from .config import get_settings

_transport: httpx.BaseTransport | None = None


def set_transport(t: httpx.BaseTransport | None) -> None:
    """Tests route Hub calls to an in-process fake."""
    global _transport
    _transport = t


class HubUnavailable(Exception):
    pass


def _client() -> httpx.Client:
    return httpx.Client(base_url=get_settings().hub_url.rstrip("/"), timeout=8.0, transport=_transport)


def _headers(token: str | None) -> dict[str, str]:
    if token:
        return {"Authorization": f"Bearer {token}"}
    key = get_settings().hub_service_key
    if not key:
        return {}
    s = get_settings()
    tenant = s.pracauth_tenant_id or s.pracauth_tenant  # PracHub needs the firm for a key not bound to one tenant
    return {"X-Prac-Service-Key": key, **({"X-Prac-Tenant": tenant} if tenant else {})}


def _get(path: str, params: dict[str, Any] | None, token: str | None) -> httpx.Response:
    try:
        with _client() as c:
            return c.get(path, params={k: v for k, v in (params or {}).items() if v not in (None, "")}, headers=_headers(token))
    except httpx.HTTPError as e:
        raise HubUnavailable(str(e)) from e


def search_parties(q: str, *, entity_type: str | None = None, role: str | None = None, limit: int = 20,
                   token: str | None = None) -> list[dict[str, Any]]:
    r = _get("/api/parties/search", {"q": q, "entity_type": entity_type, "role": role, "limit": limit}, token)
    if r.status_code != 200:
        raise HubUnavailable(f"party search failed: HTTP {r.status_code}")
    data = r.json()
    return data.get("items", data) if isinstance(data, dict) else data


def get_party(party_id: str, *, token: str | None = None) -> dict[str, Any] | None:
    r = _get(f"/api/parties/{party_id}", None, token)
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise HubUnavailable(f"party lookup failed: HTTP {r.status_code}")
    return r.json()


def snapshot(party: dict[str, Any]) -> dict[str, Any]:
    """The display fields an app keeps next to party_id."""
    pi = party.get("primary_identifier") or ""
    if isinstance(pi, dict):  # PracHub shape {"type": "CIN", "value": "..."}
        pi = pi.get("value") or ""
    return {
        "party_id": str(party.get("id")),
        "name": party.get("display_name") or party.get("legal_name") or party.get("name") or "",
        "entity_type": party.get("entity_type") or "",
        "primary_identifier": pi,
    }


def require_party_snapshot(party_id: str, token: str | None) -> dict[str, Any]:
    """Resolve a party for a write; 422 if Hub does not know it, 503 if Hub is down."""
    try:
        p = get_party(party_id, token=token)
    except HubUnavailable:
        raise HTTPException(503, {"code": "hub_unavailable", "message": "PracHub (party master) is unreachable"})
    if p is None:
        raise HTTPException(422, {"code": "unknown_party", "message": "Party not found in PracHub"})
    return snapshot(p)


def catalogue(token: str) -> list[dict[str, Any]]:
    """The apps this person can open (PracHub launcher, `GET /api/catalogue`), for the top-bar app grid.

    Each tile keeps PracHub's fields; manifest nav entries get an absolute `url` (web_url + path) so the grid can link
    straight to an app's sections. Raises HubUnavailable when PracHub cannot be reached or refuses the call."""
    r = _get("/api/catalogue", None, token)
    if r.status_code != 200:
        raise HubUnavailable(f"catalogue returned {r.status_code}")
    tiles = []
    for t in (r.json().get("tiles") or []):
        base = str(t.get("web_url") or "").rstrip("/")
        nav = []
        for n in t.get("nav") or []:
            if not isinstance(n, dict) or not n.get("label"):
                continue
            url = n.get("url") or (base + "/" + str(n.get("path") or "").lstrip("/") if base else "")
            if url:
                nav.append({"label": n["label"], "url": url})
        tiles.append({"app_key": t.get("app_key"), "name": t.get("name"), "description": t.get("description") or "",
                      "icon": t.get("icon") or "", "web_url": t.get("web_url"), "status": t.get("status"),
                      "category": t.get("category") or "", "nav": nav})
    return tiles
