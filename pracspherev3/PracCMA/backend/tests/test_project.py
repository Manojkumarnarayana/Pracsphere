"""Project report on a CMA report: questionnaire, sections as a checklist, drafts (answers and pracAI), exports."""
from __future__ import annotations

import io
import json

import httpx
import pytest
from sqlalchemy import select

from app import pracai_client
from app.config import get_settings
from app.database import SessionLocal
from app.models import AuditLog, ProjectReport

from .test_cma_api import _make, ok

ANSWERS = {
    "one_line": "We process and sell packaged millet snacks to retail stores in Telangana",
    "year_started": "2019",
    "business_model": "B2B (sells to businesses)",
    "main_product": "Packaged millet snacks",
    "promoters": [{"name": "A. Test Founder", "role": "Managing Director", "background": "10 years in FMCG distribution"}],
    "use_of_funds": [{"purpose": "Raw material stock", "amount": 3000000}, {"purpose": "Debtors", "amount": 2000000}],
    "approvals": "GST\nUdyam\nFSSAI",
}


@pytest.fixture()
def rep(http, login):
    return _make(http, login("member"))


def test_meta_lists_questions_and_sections(http, login):
    m = ok(http.get("/api/project/meta", headers=login("viewer")))
    assert [s["key"] for s in m["sections"]][:2] == ["cover", "executive_summary"] and len(m["sections"]) == 14
    keys = [q["key"] for g in m["groups"] for q in g["questions"]]
    assert "promoters" in keys and "use_of_funds" in keys and "security_offered" in keys
    assert m["ai"] == {"configured": False}


def test_view_defaults_and_financials_from_engine(http, login, rep):
    v = ok(http.get(f"/api/reports/{rep['id']}/project", headers=login("viewer")))
    assert v["defaults"] == {"purpose": "Bank loan: working capital", "tone": "Formal"}  # CC limit asked, no new term loan
    assert v["reviewed"] == {"done": 0, "total": 14}
    assert all(s["status"] == "not_started" for s in v["sections"])
    fin = v["financial"]
    res = ok(http.get(f"/api/reports/{rep['id']}/results", headers=login("viewer")))
    assert [y["fy_end"] for y in fin["years"]] == [y["fy_end"] for y in res["years"]]
    net = next(r for r in fin["rows"] if r["key"] == "net_sales")["values"]
    form2 = next(t for t in res["tabs"] if t["key"] == "form2")["rows"]
    assert net == pytest.approx(next(r for r in form2 if r["key"] == "net_sales")["values"], abs=0.01)
    assert fin["loan"]["working_capital_limit"] == 5000000 and fin["loan"]["term_loan"] == 0
    dscr = next(r for r in fin["rows"] if r["key"] == "dscr")["values"]
    assert dscr[: fin["n_actual"]] == [None] * fin["n_actual"]  # DSCR only for projected years


def test_answers_validated_and_levels(http, login, rep):
    m, v = login("member"), login("viewer")
    url = f"/api/reports/{rep['id']}/project/answers"
    assert http.put(url, json={"answers": ANSWERS}, headers=v).status_code == 403
    assert http.put(url, json={"answers": {"nope": "x"}}, headers=m).status_code == 422
    assert http.put(url, json={"answers": {"stage": "Sideways"}}, headers=m).status_code == 422
    d = ok(http.put(url, json={"answers": ANSWERS}, headers=m))
    assert d["answers"]["promoters"][0]["name"] == "A. Test Founder"
    assert d["answered"]["done"] >= len(ANSWERS)
    d = ok(http.put(url, json={"answers": {"year_started": None}}, headers=m))
    assert "year_started" not in d["answers"]


def test_fill_from_answers_every_section(http, login, rep):
    m = login("member")
    ok(http.put(f"/api/reports/{rep['id']}/project/answers", json={"answers": ANSWERS}, headers=m))
    for s in ok(http.get("/api/project/meta", headers=m))["sections"]:
        d = ok(http.post(f"/api/reports/{rep['id']}/project/sections/{s['key']}/draft", json={"mode": "template"}, headers=m))
        sec = next(x for x in d["sections"] if x["key"] == s["key"])
        assert sec["content"].strip() and sec["source"] == "template" and sec["status"] == "written", s["key"]
    secs = {x["key"]: x for x in d["sections"]}
    assert "A. Test Founder" in secs["management"]["content"]
    assert "Security offered" in " ".join(secs["funding_request"]["missing"])  # not answered: asked for, not invented
    assert "[to be provided:" in secs["funding_request"]["content"]
    assert "| Raw material stock | 30.00 |" in secs["funding_request"]["content"]  # Rs. in lakhs
    assert "PracCMA Test Industries" in secs["cover"]["content"]


def test_review_is_a_checklist(http, login, rep):
    m = login("member")
    base = f"/api/reports/{rep['id']}/project/sections"
    r = http.put(f"{base}/market/review", json={"reviewed": True}, headers=m)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "empty_section"
    d = ok(http.put(f"{base}/financial_plan/review", json={"reviewed": True}, headers=m))  # tables only is enough
    assert d["reviewed"]["done"] == 1
    ok(http.put(f"{base}/risks", json={"content": "### Risks\n\nPrices of millets."}, headers=m))
    d = ok(http.put(f"{base}/risks/review", json={"reviewed": True}, headers=m))
    assert d["reviewed"]["done"] == 2
    d = ok(http.put(f"{base}/risks", json={"content": "### Risks\n\nPrices of millets and packaging."}, headers=m))
    risks = next(x for x in d["sections"] if x["key"] == "risks")
    assert risks["reviewed"] is False and risks["source"] == "manual" and d["reviewed"]["done"] == 1
    with SessionLocal() as db:
        actions = set(db.scalars(select(AuditLog.action)))
    assert {"project_report.section_reviewed", "project_report.section_changed"} <= actions


def test_ai_draft_goes_through_pracai_and_flags_figures(http, login, rep, monkeypatch):
    m = login("member")
    ok(http.put(f"/api/reports/{rep['id']}/project/answers", json={"answers": ANSWERS}, headers=m))
    url = f"/api/reports/{rep['id']}/project/sections/funding_request/draft"
    r = http.post(url, json={"mode": "ai"}, headers=m)
    assert r.status_code == 503 and r.json()["detail"]["code"] == "pracai_unavailable"

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"], seen["body"], seen["headers"] = request.url.path, json.loads(request.content), request.headers
        facts = json.loads(seen["body"]["input"]["text"])
        wc = facts["loan"]["working_capital_limit_asked"]
        md = (f"The business asks for a cash credit limit of Rs. {wc} lakhs.\n\n"
              "The promoter owns property worth Rs. 45 lakhs.\n\nSecurity: [to be provided: security offered]")
        return httpx.Response(200, json={"output": {"markdown": md, "missing": ["Security offered"]}})

    s = get_settings()
    monkeypatch.setattr(s, "pracai_service_key", "test-key")
    pracai_client.set_transport(httpx.MockTransport(handler))
    try:
        d = ok(http.post(url, json={"mode": "ai"}, headers=m))
    finally:
        pracai_client.set_transport(None)
    assert seen["path"] == "/api/tasks/structured_json/run"
    assert seen["body"]["data_class"] == "client_confidential" and seen["body"]["purpose"] == "drafting"
    assert seen["headers"]["X-Prac-Service-Key"] == "test-key"
    assert "Never invent" in seen["body"]["input"]["instructions"]
    facts = json.loads(seen["body"]["input"]["text"])
    assert "Net sales" in facts["financials"]["rows"] and facts["purpose_of_report"] == "Bank loan: working capital"
    sec = next(x for x in d["sections"] if x["key"] == "funding_request")
    assert sec["source"] == "ai" and sec["missing"] == ["Security offered"]
    assert sec["unverified"] == ["45"]  # the made-up property value is flagged; the asked limit is not
    assert sec["placeholders"] == 1


def test_cover_has_no_ai(http, login, rep):
    r = http.post(f"/api/reports/{rep['id']}/project/sections/cover/draft", json={"mode": "ai"}, headers=login("member"))
    assert r.status_code == 422


def test_exports(http, login, rep):
    m = login("member")
    ok(http.put(f"/api/reports/{rep['id']}/project/answers", json={"answers": ANSWERS}, headers=m))
    for key in ("executive_summary", "funding_request", "financial_plan"):
        ok(http.post(f"/api/reports/{rep['id']}/project/sections/{key}/draft", json={"mode": "template"}, headers=m))
    v = login("viewer")
    r = ok(http.get(f"/api/reports/{rep['id']}/project.docx", headers=v))
    assert "_Project_Report.docx" in r.headers["content-disposition"]
    from docx import Document
    text = "\n".join(p.text for p in Document(io.BytesIO(r.content)).paragraphs)
    assert "11. Loan request" in text and "DRAFT" in text and "Summary of financials (Rs. in lakhs)" in text
    r = ok(http.get(f"/api/reports/{rep['id']}/project.pdf", headers=v))
    assert r.content[:4] == b"%PDF" and len(r.content) > 3000


def test_copy_and_delete_carry_the_project(http, login, rep):
    m, mgr = login("member"), login("manager")
    ok(http.put(f"/api/reports/{rep['id']}/project/answers", json={"answers": ANSWERS}, headers=m))
    ok(http.put(f"/api/reports/{rep['id']}/project/sections/risks", json={"content": "Prices."}, headers=m))
    ok(http.put(f"/api/reports/{rep['id']}/project/sections/risks/review", json={"reviewed": True}, headers=m))
    new = ok(http.post(f"/api/reports/{rep['id']}/copy", headers=m), 201)
    v = ok(http.get(f"/api/reports/{new['id']}/project", headers=m))
    assert v["answers"]["one_line"] == ANSWERS["one_line"]
    risks = next(x for x in v["sections"] if x["key"] == "risks")
    assert risks["content"] == "Prices." and risks["reviewed"] is False
    assert http.delete(f"/api/reports/{rep['id']}", headers=mgr).status_code == 204
    with SessionLocal() as db:
        assert len(list(db.scalars(select(ProjectReport)))) == 1
