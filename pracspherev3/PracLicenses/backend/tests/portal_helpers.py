"""Client-portal feed helpers for tests (gap1 P1-03)."""
from __future__ import annotations

SVC_PORTAL = "svc-portal"


def portal_on(http, staff_headers, party, tenant, monkeypatch, shared: bool = True) -> dict:  # noqa: ANN001
    """Switch the feeds on, share `party` (as the given staff user) and return the portal's request headers."""
    monkeypatch.setenv("PORTAL_ENABLED", "true")
    r = http.put(f"/api/parties/{party}/portal-share", headers=staff_headers, json={"shared": shared})
    assert r.status_code == 200, r.text
    return {"X-Prac-Service-Key": SVC_PORTAL, "X-Prac-Tenant": tenant, "X-Prac-On-Behalf-Of": "client-user-1"}
