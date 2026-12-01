"""HARD RULE 3: every work type is a checklist. Steps complete in any order; the only locks are evidence and maker-checker."""
from __future__ import annotations

from app.templates import TEMPLATES

from .helpers import code_of, company, ok


def _kind_with_review() -> str:
    for k, t in TEMPLATES.items():
        evs = {s.get("evidence", "none") for s in t["steps"]}
        if "review" in evs and any(s.get("after_review") for s in t["steps"]):
            return k
    raise AssertionError("every app needs at least one maker-checker template")


def test_templates_are_checklists():
    for k, t in TEMPLATES.items():
        assert t["label"] and t["steps"], k
        keys = [s["key"] for s in t["steps"]]
        assert len(keys) == len(set(keys)), f"duplicate step keys in {k}"
        assert not any("depends_on" in s for s in t["steps"]), "ordering is guidance only"


def test_checklist_any_order_evidence_and_maker_checker(http, hub, login):
    prep, rev = login("member", "prep@acme.test", "Pia Preparer"), login("member", "rev@acme.test", "Ravi Reviewer")
    party = company(hub)
    kind = _kind_with_review()
    w = ok(http.post("/api/work", headers=prep, json={"kind": kind, "party_id": party, "due_date": "2030-01-31"}), 201)
    assert w["status"] == "open" and w["progress"]["done"] == 0 and w["progress"]["total"] == len(TEMPLATES[kind]["steps"])
    steps = {s["key"]: s for s in w["steps"]}
    tmpl = {s["key"]: s for s in TEMPLATES[kind]["steps"]}
    review = next(k for k, s in tmpl.items() if s.get("evidence") == "review")
    gated = next(k for k, s in tmpl.items() if s.get("after_review"))
    free = [k for k, s in tmpl.items() if s.get("evidence", "none") == "none" and not s.get("after_review")]
    # any order: the last free step first
    if free:
        w = ok(http.post(f"/api/work/{w['id']}/steps/{steps[free[-1]]['id']}/done", headers=prep, json={}))
        assert w["progress"]["done"] == 1
    # maker-checker: gated step locked with its reason; preparer cannot review
    assert next(s for s in w["steps"] if s["key"] == gated)["locked_reason"]
    assert code_of(http.post(f"/api/work/{w['id']}/steps/{steps[gated]['id']}/done", headers=prep, json={"evidence_value": "X1"})) == "step_locked"
    assert code_of(http.post(f"/api/work/{w['id']}/steps/{steps[review]['id']}/done", headers=prep, json={})) == "step_locked"
    assert code_of(http.post(f"/api/work/{w['id']}/steps/{steps[review]['id']}/na", headers=rev, json={})) == "step_locked"
    w = ok(http.post(f"/api/work/{w['id']}/steps/{steps[review]['id']}/done", headers=rev, json={"note": "checked"}))
    assert w["review_done"]
    # evidence: a reference / document step refuses an empty value
    for k, s in tmpl.items():
        if s.get("evidence") in ("reference", "document") and not w["steps"][[x["key"] for x in w["steps"]].index(k)]["done"]:
            assert code_of(http.post(f"/api/work/{w['id']}/steps/{steps[k]['id']}/done", headers=prep, json={})) == "evidence_required"
    # finish everything in reverse order
    for st in reversed(w["steps"]):
        if not st["done"] and not st["not_applicable"]:
            body = {"evidence_value": "REF-123"} if st["evidence"] in ("reference", "document") else {}
            h = rev if st["evidence"] == "review" else prep
            w = ok(http.post(f"/api/work/{w['id']}/steps/{st['id']}/done", headers=h, json=body))
    assert w["status"] == "done" and w["progress"]["done"] == w["progress"]["total"] and w["completed_on"]
    # undo reopens; a custom step can be added
    w = ok(http.post(f"/api/work/{w['id']}/steps/{w['steps'][0]['id']}/undo", headers=prep))
    assert w["status"] == "open"
    w = ok(http.post(f"/api/work/{w['id']}/steps", headers=prep, json={"title": "Call the client"}), 201)
    assert w["steps"][-1]["custom"] and w["progress"]["total"] == len(TEMPLATES[kind]["steps"]) + 1
    lst = ok(http.get(f"/api/work?party_id={party}", headers=prep))
    assert lst["total"] == 1 and lst["items"][0]["party"]["name"].startswith("Willfine")


def test_viewer_cannot_change_work(http, hub, login):
    party = company(hub)
    kind = next(iter(TEMPLATES))
    w = ok(http.post("/api/work", headers=login("member"), json={"kind": kind, "party_id": party}), 201)
    v = login("viewer")
    assert http.post(f"/api/work/{w['id']}/steps/{w['steps'][0]['id']}/done", headers=v, json={}).status_code == 403
    assert ok(http.get(f"/api/work/{w['id']}", headers=v))["id"] == w["id"]
