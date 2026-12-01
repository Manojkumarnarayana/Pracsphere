"""PracFinance link (spec 06 s3): firm header, untracked assets, reimbursements settled in Finance, paid callback."""
from __future__ import annotations

import httpx
from sqlalchemy import select

from app import finance_client
from app.database import SessionLocal
from app.models import Claim, PayGroup
from app.services import payroll as pr

from .test_hrms import w  # noqa: F401  (fixture)

FIN_KEY = {"X-Prac-Service-Key": "svc-finance"}


def test_untracked_assets_count_as_unknown(w, finance):  # noqa: F811
    e, h = w.hire("E001", "Anil")
    orig = finance._handle

    def untracked(req):  # noqa: ANN001, ANN202
        r = orig(req)
        if req.url.path == "/api/int/assets/assignments" and r.status_code == 200:
            return httpx.Response(200, json={"items": [], "tracked": False})
        return r
    finance_client.set_transport(httpx.MockTransport(untracked))
    x = w.post(f"/employees/{e['id']}/exit", {"resignation_date": "2026-09-01"}, h)
    r = w.http.post(f"/api/exits/{x['id']}/complete", json={}, headers=w.admin)
    assert r.status_code == 409 and r.json()["detail"]["finance"] == "unknown"  # never "clear" without a real check


def test_reimbursement_via_finance_carries_entity_and_firm_and_paid_callback(w, finance):  # noqa: F811
    boss, hb = w.hire("E001", "Boss")
    e, h = w.hire("E002", "Anil", manager=boss["id"])
    with SessionLocal() as db:
        g = db.get(PayGroup, __import__("uuid").UUID(w.ids["group"]))
        g.entity_name = "Willfine Innovations Private Limited"
        db.commit()
    cat = w.post("/expense-categories", {"name": "Travel"})["id"]
    cl = w.post("/claims", {"title": "Client visit", "settle_via": "finance",
                            "lines": [{"category_id": cat, "spent_on": "2026-04-10", "amount": 1200, "has_receipt": True}]}, h)
    w.post(f"/claims/{cl['id']}/submit", {}, h, code=200)
    cl = w.post(f"/claims/{cl['id']}/decide", {"decision": "approve"}, hb, code=200)
    assert cl["status"] == "posted"
    with SessionLocal() as db:
        assert pr.send_postings(db)["sent"] == 1
        tenant = db.scalar(select(Claim)).tenant_id
    post = finance.posts[0]
    assert post["path"] == "/api/int/reimbursements" and post["body"]["entity"] == "Willfine Innovations Private Limited"
    assert finance.tenants == {tenant}
    r = w.http.post(f"/api/int/finance/claims/{cl['id']}/paid", headers={**FIN_KEY, "X-Prac-Tenant": "other-firm"})
    assert r.status_code == 404
    r = w.http.post(f"/api/int/finance/claims/{cl['id']}/paid", headers={**FIN_KEY, "X-Prac-Tenant": tenant})
    assert r.status_code == 200 and r.json()["status"] == "paid"
    again = w.http.post(f"/api/int/finance/claims/{cl['id']}/paid", headers={**FIN_KEY, "X-Prac-Tenant": tenant})
    assert again.status_code == 200 and again.json()["status"] == "paid"
