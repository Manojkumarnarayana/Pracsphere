"""gap1 P2-07: a playbook step asks PracDraftDesk for its paper server to server (services/draftdesk.py)."""
from __future__ import annotations

import json

import httpx
import pytest

from app.config import get_settings
from app.services import draftdesk

from .helpers import code_of, ok
from .test_playbooks import _steps, abc  # noqa: F401  (abc is a fixture)


@pytest.fixture()
def desk(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "draftdesk_url", "http://draftdesk.test")
    monkeypatch.setattr(s, "draftdesk_service_key", "svc-lic-test")
    calls: list[httpx.Request] = []
    made: dict[str, dict] = {}

    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        key = req.headers["idempotency-key"]
        if key not in made:
            made[key] = {"id": f"d{len(made) + 1}", "draft_no": f"DD/2026-27/0000{len(made) + 1}", "status": "draft",
                         "url": "http://web/drafts/d1", "created": True, "missing": []}
            return httpx.Response(201, json=made[key])
        return httpx.Response(200, json={**made[key], "created": False})

    draftdesk.set_transport(httpx.MockTransport(handle))
    yield calls
    draftdesk.set_transport(None)


def test_pos_form1_requested_once_prefilled_with_the_firm(http, login, abc, desk):  # noqa: F811
    h = login("member", "lucky@acme.test", "Lucky")
    w = ok(http.post("/api/work", headers=h, json={"kind": "firm_registration", "party_id": abc}), 201)
    sid = _steps(w)["form1"]["id"]
    r = ok(http.post(f"/api/work/{w['id']}/steps/{sid}/request-draft", headers=h))
    assert r["created"] and r["draft_no"].startswith("DD/")
    body = json.loads(desk[0].content)
    assert body["template_code"] == "firm_registration_form_1" and body["parties"] == [{"slot_key": "firm", "party_id": abc}]
    assert desk[0].headers["idempotency-key"] == f"praclicenses:{w['id']}:form1" and desk[0].headers["x-prac-tenant"]
    again = ok(http.post(f"/api/work/{w['id']}/steps/{sid}/request-draft", headers=h))
    assert again["draft_id"] == r["draft_id"] and again["created"] is False
    # the step is not ticked by the request
    w = ok(http.get(f"/api/work/{w['id']}", headers=h))
    assert _steps(w)["form1"]["done_on"] is None


def test_neg_request_draft(http, login, abc, monkeypatch):  # noqa: F811
    h = login("member", "lucky@acme.test", "Lucky")
    w = ok(http.post("/api/work", headers=h, json={"kind": "firm_registration", "party_id": abc}), 201)
    no_link = http.post(f"/api/work/{w['id']}/steps/{_steps(w)['queries']['id']}/request-draft", headers=h)
    assert no_link.status_code == 422 and code_of(no_link) == "no_draft_template"
    off = http.post(f"/api/work/{w['id']}/steps/{_steps(w)['form1']['id']}/request-draft", headers=h)
    assert off.status_code == 503 and code_of(off) == "draftdesk_unavailable"
    viewer = login("viewer", "v@acme.test", "V")
    assert http.post(f"/api/work/{w['id']}/steps/{_steps(w)['form1']['id']}/request-draft", headers=viewer).status_code == 403
