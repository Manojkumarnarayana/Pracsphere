"""Small helpers shared by this app's tests (synthetic data only: made-up names and numbers)."""
from __future__ import annotations


def ok(r, code=200):  # noqa: ANN001, ANN201
    assert r.status_code == code, r.text
    return r.json()


def code_of(r) -> str:  # noqa: ANN001
    d = r.json().get("detail")
    return d.get("code") if isinstance(d, dict) else (r.json().get("error") or str(d))


def debtor(hub, name="UAT-GAP1-P3-04 Debtor", **kw) -> str:  # noqa: ANN001
    """A fictional corporate debtor in the fake PracHub (format-valid, made-up identifiers)."""
    return hub.add_party(name, "company", pan="AAZCU0304D", **kw)


def engagement(http, hub, h, **kw) -> dict:  # noqa: ANN001
    body = {"reference": "UAT-GAP1-P3-04", "party_id": debtor(hub), "process": "cirp", "commencement_date": "2026-04-01",
            "nclt_bench": "Hyderabad Bench", "nclt_case_no": "CP(IB) 304/2026", "ip_name": "UAT IP", **kw}
    return ok(http.post("/api/engagements", headers=h, json=body), 201)


def claim(http, eid, h, name, cls, amount, **kw) -> dict:  # noqa: ANN001
    body = {"claimant_name": name, "creditor_class": cls, "received_on": "2026-04-10", "amount_claimed": amount, **kw}
    return ok(http.post(f"/api/engagements/{eid}/claims", headers=h, json=body), 201)


def admit(http, cid, h, amount=None, status=None, reason="") -> dict:  # noqa: ANN001
    return ok(http.post(f"/api/claims/{cid}/decide", headers=h,
                        json={"status": status or "admitted", "amount_admitted": amount, "reason": reason}))


def step(item: dict, key: str) -> dict:
    return next(s for s in item["steps"] if s["key"] == key)
