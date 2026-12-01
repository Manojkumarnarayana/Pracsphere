"""Firms served by this deployment (decision D-26, replacing D-11's one firm per deployment).

`FIRMS` lists them as `slug|tenant_id|host,host` entries separated by `;`, for example
`sai|9b1c...|portal.saiassociates.in;hema|41aa...|portal.hemalaw.in`. Each firm is a PracAuth staff tenant; clients share the
one client tenant and see, on a given portal address, only their links with that address's firm. With `FIRMS` empty the
deployment serves the single firm `FIRM_SLUG` / `PRACAUTH_TENANT_ID` exactly as before.

Which firm a client request is for: the `X-Portal-Firm` header (a slug, sent by the web app when the address carried
`?firm=`), else the request's host, else the only firm. Staff requests are always for the staff member's own tenant.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

from fastapi import Request

from ..config import get_settings
from .party_scope import deny


@dataclass(frozen=True)
class Firm:
    slug: str
    tenant_id: str
    hosts: tuple[str, ...] = ()


@lru_cache(maxsize=8)
def _parse(raw: str, slug: str, tenant: str) -> tuple[Firm, ...]:
    out: list[Firm] = []
    for part in (p.strip() for p in raw.split(";")):
        if not part:
            continue
        bits = [b.strip() for b in part.split("|")]
        if len(bits) < 2 or not bits[0] or not bits[1]:
            raise ValueError(f"FIRMS entry {part!r}: expected slug|tenant_id|hosts")
        hosts = tuple(h.strip().lower() for h in (bits[2] if len(bits) > 2 else "").split(",") if h.strip())
        out.append(Firm(bits[0].lower(), bits[1], hosts))
    if not out and tenant:
        out.append(Firm(slug.lower(), tenant))
    if len({f.slug for f in out}) != len(out) or len({f.tenant_id for f in out}) != len(out):
        raise ValueError("FIRMS: every slug and tenant id must be unique")
    return tuple(out)


def all_firms() -> tuple[Firm, ...]:
    s = get_settings()
    return _parse(s.firms, s.firm_slug, s.pracauth_tenant_id)


def by_tenant(tenant_id: str | None) -> Firm | None:
    return next((f for f in all_firms() if tenant_id and f.tenant_id == tenant_id), None)


def by_slug(slug: str | None) -> Firm | None:
    return next((f for f in all_firms() if slug and f.slug == slug.strip().lower()), None)


def is_firm(tenant_id: str | None) -> bool:
    return by_tenant(tenant_id) is not None


def base_url(tenant_id: str) -> str:
    """The firm's portal address for links in e-mails and payment returns: its first host, else WEB_URL."""
    s = get_settings()
    f = by_tenant(tenant_id)
    if f is None or not f.hosts:
        return s.web_url.rstrip("/")
    scheme = urlsplit(s.web_url).scheme or "https"
    return f"{scheme}://{f.hosts[0]}"


def _host(request: Request) -> str:
    return (request.headers.get("host") or "").split(":")[0].strip().lower()


def for_request(request: Request) -> Firm:
    """The firm a client (or public) request is for; 404 `unknown_firm` when it cannot be told."""
    firms = all_firms()
    slug = request.headers.get("x-portal-firm") or request.query_params.get("firm")
    if slug:
        f = by_slug(slug)
        if f is None:
            raise deny(404, "unknown_firm", "Unknown firm")
        return f
    host = _host(request)
    f = next((x for x in firms if host and host in x.hosts), None)
    if f is not None:
        return f
    if len(firms) == 1:
        return firms[0]
    raise deny(404, "unknown_firm", "Open the portal from your firm's portal address")
