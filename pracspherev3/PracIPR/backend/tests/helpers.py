"""Small helpers shared by this app's tests."""
from __future__ import annotations


def ok(r, code=200):  # noqa: ANN001, ANN201
    assert r.status_code == code, r.text
    return r.json()


def code_of(r) -> str:  # noqa: ANN001
    d = r.json().get("detail")
    return d.get("code") if isinstance(d, dict) else (r.json().get("error") or str(d))


def company(hub, name="Willfine Innovations Private Limited", **kw) -> str:  # noqa: ANN001
    return hub.add_party(name, "company", cin="U72900TG2020PTC123456", pan="AAACW1234A", sub_type="private_limited", **kw)
