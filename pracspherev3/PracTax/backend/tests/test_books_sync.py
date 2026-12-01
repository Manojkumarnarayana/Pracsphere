"""Books figures from PracBills (contract 24): link by PAN, copy a year, repeat, changed figures, failures."""
import httpx
import pytest

from app import books_client
from app.config import settings

BID = "11111111-1111-1111-1111-111111111111"


class FakeBills:
    def __init__(self, pan):
        self.businesses = [{"id": BID, "name": "Sharma books", "pan": pan, "gstin": "", "is_active": True}]
        self.calls, self.fail = [], None
        self.summary = {"business": self.businesses[0], "fy": "2026-27", "turnover": "2500000.00", "cost_of_goods_sold": "1500000.00",
                        "gross_profit": "1000000.00", "purchases": "1600000.00", "expenses": "400000.00", "other_income": "20000.00",
                        "net_profit": "620000.00", "receipts": {"cash": "300000.00", "bank_and_digital": "2100000.00"},
                        "expenses_by_category": [{"category": "Rent", "amount": "240000.00"}], "other_income_by_category": [],
                        "gst_on_sales": "125000.00", "documents": 84, "generated_at": "2026-11-13T09:00:00Z"}

    def transport(self):
        def handler(req: httpx.Request) -> httpx.Response:
            self.calls.append((req.url.path, dict(req.url.params), req.headers.get("x-prac-service-key")))
            if self.fail:
                return httpx.Response(self.fail, json={"detail": "x"})
            if req.url.path == "/api/sync/businesses":
                return httpx.Response(200, json={"items": self.businesses})
            if req.url.path == f"/api/sync/businesses/{BID}/books-summary":
                return httpx.Response(200, json=self.summary)
            return httpx.Response(404, json={"detail": "nope"})
        return httpx.MockTransport(handler)


@pytest.fixture()
def bills(firm):
    old = (settings.pracbills_url, settings.pracbills_service_key)
    settings.pracbills_url, settings.pracbills_service_key = "http://pracbills.test", "psk_test"
    fb = FakeBills(firm["pan"])
    books_client.set_transport(fb.transport())
    yield fb
    books_client.set_transport(None)
    settings.pracbills_url, settings.pracbills_service_key = old


def run(client, auth, cid, code=200, fy="2026-27"):
    r = client.post("/api/books-sync/run", headers=auth, json={"client_id": cid, "fy": fy})
    assert r.status_code == code, r.text
    return r.json()


def test_not_connected(client, auth, firm):
    st = client.get("/api/books-sync/status", headers=auth, params={"client_id": firm["id"]}).json()
    assert st["connected"] is False and st["mode"] == "off"
    assert run(client, auth, firm["id"], 503)["detail"]["code"] == "books_unavailable"
    assert client.get("/api/books-sync/status", params={"client_id": firm["id"]}).status_code in (401, 403)


def test_copy_repeat_and_change(client, auth, firm, bills):
    cid = firm["id"]
    biz = client.get("/api/books-sync/businesses", headers=auth, params={"client_id": cid}).json()["items"]
    assert biz[0]["match"] == "pan"
    res = run(client, auth, cid)  # no link yet: the business with the same PAN is linked
    assert res["first"] is True and res["changes"] == [] and res["link"]["business_id"] == BID and res["suggestion"] is None
    s = res["summary"]
    assert (s["turnover"], s["net_profit"], s["receipts_cash"], s["receipts_bank"]) == (2500000.0, 620000.0, 300000.0, 2100000.0)
    assert s["detail"]["expenses_by_category"][0]["category"] == "Rent" and s["detail"]["documents"] == 84
    assert bills.calls[-1] == (f"/api/sync/businesses/{BID}/books-summary", {"fy": "2026-27"}, "psk_test")

    again = run(client, auth, cid)
    assert again["first"] is False and again["changes"] == [] and again["summary"]["previous"] is None

    bills.summary = {**bills.summary, "turnover": "2600000.00", "net_profit": "720000.00"}
    third = run(client, auth, cid)
    assert {c["field"]: (c["was"], c["now"]) for c in third["changes"]} == {
        "turnover": (2500000.0, 2600000.0), "net_profit": (620000.0, 720000.0)}
    assert third["summary"]["previous"]["turnover"] == 2500000.0
    rows = client.get("/api/books-sync/summaries", headers=auth, params={"client_id": cid}).json()["items"]
    assert len(rows) == 1 and rows[0]["turnover"] == 2600000.0


def test_suggestion_and_link_rules(client, auth, person, firm, bills):
    # an individual not marked as having business income, whose books show sales
    bills.businesses[0]["pan"] = person["pan"]
    bills.summary = {**bills.summary, "business": bills.businesses[0]}
    assert "business income" in run(client, auth, person["id"])["suggestion"]
    assert client.delete("/api/books-sync/link", headers=auth, params={"client_id": person["id"]}).status_code == 204

    bills.businesses[0]["pan"] = "AAAAA0000A"
    assert run(client, auth, person["id"], 409)["detail"]["code"] == "not_linked"
    r = client.put("/api/books-sync/link", headers=auth, json={"client_id": person["id"], "business_id": BID})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "pan_mismatch"
    assert run(client, auth, firm["id"], 422, fy="2026")["detail"]["code"] == "invalid_fy"
    bills.fail = 403
    assert run(client, auth, firm["id"], 502)["detail"]["code"] == "books_refused"
    bills.fail = 500
    assert run(client, auth, firm["id"], 503)["detail"]["code"] == "books_unavailable"


def test_pracfinancials_as_the_source(client, auth, firm, bills):
    """PracFinancials serves the same feed from a company's final statements; the link remembers which app it reads."""
    old = (settings.pracfinancials_url, settings.pracfinancials_service_key)
    settings.pracfinancials_url, settings.pracfinancials_service_key = "http://pracfinancials.test", "psk_fin"
    try:
        cid = firm["id"]
        client.delete("/api/books-sync/link", headers=auth, params={"client_id": cid})
        st = client.get("/api/books-sync/status", headers=auth, params={"client_id": cid}).json()
        assert {s["app"]: s["connected"] for s in st["sources"]} == {"pracbills": True, "pracfinancials": True}
        biz = client.get("/api/books-sync/businesses", headers=auth, params={"client_id": cid, "source": "pracfinancials"}).json()
        assert biz["source"] == "pracfinancials" and biz["items"][0]["match"] == "pan"
        bills.summary = {**bills.summary, "statements": {"version_no": 2, "pat": "450000.00"}}
        r = client.post("/api/books-sync/run", headers=auth, json={"client_id": cid, "fy": "2026-27", "source": "pracfinancials"})
        assert r.status_code == 200, r.text
        res = r.json()
        assert res["link"]["source_app"] == "pracfinancials" and res["summary"]["source_name"] == "PracFinancials"
        assert res["summary"]["detail"]["statements"]["version_no"] == 2
        assert bills.calls[-1][2] == "psk_fin"  # PracFinancials's key, not PracBills's
        assert client.get("/api/books-sync/businesses", headers=auth, params={"client_id": cid, "source": "nope"}).status_code == 422
        client.delete("/api/books-sync/link", headers=auth, params={"client_id": cid})
    finally:
        settings.pracfinancials_url, settings.pracfinancials_service_key = old
