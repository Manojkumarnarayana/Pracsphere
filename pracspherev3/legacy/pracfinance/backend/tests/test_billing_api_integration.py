"""End-to-end PracBilling API tests against PostgreSQL.

Each test bootstraps its own organisation/entity/user (scripts.seed_billing_demo.bootstrap_entity),
calls the real FastAPI app through the authorization middleware, and checks ledger integrity.
Skipped automatically when the database is unreachable."""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import func, select, text

from app.accounting.models import Journal, JournalLine
from app.db.session import SessionLocal, engine
from app.main import app
from app.modules.security.models import RolePermission, SecurityPermission, SecurityRole, SecurityUser, UserRoleAssignment
from scripts.seed_billing_demo import bootstrap_entity

TODAY = date.today()
D = Decimal


async def _db_available() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("select 1"))
        return True
    except Exception:
        return False


@pytest.fixture(autouse=True)
async def _fresh_pool():
    # asyncpg connections are bound to the event loop that created them; each test has its own loop.
    await engine.dispose()
    if not await _db_available():
        pytest.skip("PostgreSQL is not available")
    yield
    await engine.dispose()


@pytest.fixture
async def ctx():
    subject = f"it-{uuid.uuid4().hex[:10]}"
    async with SessionLocal() as s:
        data = await bootstrap_entity(s, org_name=f"IT Org {subject}", subject=subject, display_name="Integration Tester")
    return data


def client(ctx, subject: str | None = None) -> httpx.AsyncClient:
    headers = {"X-User-Subject": subject or ctx["subject"], "X-Organisation-Id": ctx["organisation_id"], "X-Legal-Entity-Id": ctx["legal_entity_id"]}
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/billing", headers=headers)


def scoped(ctx, **kw):
    return {"organisation_id": ctx["organisation_id"], "legal_entity_id": ctx["legal_entity_id"], **kw}


async def ok(resp: httpx.Response, status: int = 200):
    assert resp.status_code == status, f"{resp.request.method} {resp.request.url} -> {resp.status_code}: {resp.text}"
    return resp.json()


async def ledger_balance(ctx, account_code: str) -> Decimal:
    async with SessionLocal() as s:
        acc = ctx["accounts"][account_code]
        dr = await s.scalar(select(func.coalesce(func.sum(JournalLine.debit), 0)).join(Journal).where(Journal.legal_entity_id == ctx["legal_entity_id"], JournalLine.account_id == acc))
        cr = await s.scalar(select(func.coalesce(func.sum(JournalLine.credit), 0)).join(Journal).where(Journal.legal_entity_id == ctx["legal_entity_id"], JournalLine.account_id == acc))
        return D(dr) - D(cr)


async def assert_journals_balanced(ctx):
    async with SessionLocal() as s:
        rows = (await s.execute(
            select(Journal.id, func.sum(JournalLine.debit), func.sum(JournalLine.credit)).join(JournalLine).where(Journal.legal_entity_id == ctx["legal_entity_id"]).group_by(Journal.id)
        )).all()
    assert rows, "expected journals"
    for jid, dr, cr in rows:
        assert dr == cr, f"journal {jid} unbalanced {dr} != {cr}"


async def make_customer(c: httpx.AsyncClient, ctx, **kw):
    body = scoped(ctx, name=kw.pop("name", "ABC Pvt Ltd"), gstin=kw.pop("gstin", "36AABCA1234F1Z5"), billing_address="Madhapur, Hyderabad", city="Hyderabad",
                  pincode="500081", email=kw.pop("email", "accounts@abc.example.com"), credit_terms_days=30, **kw)
    return await ok(await c.post("/customers", json=body), 201)


LAPTOP = {"item_name": "Laptop", "hsn_sac": "84713010", "unit": "Nos", "quantity": "5", "unit_price": "50000", "discount_pct": "5", "tax_rate": "18"}
MONITOR = {"item_name": "Monitor", "hsn_sac": "85285200", "unit": "Nos", "quantity": "5", "unit_price": "12000", "tax_rate": "18"}
INSTALL = {"item_name": "Installation", "hsn_sac": "9987", "unit": "LS", "quantity": "1", "unit_price": "35000", "tax_rate": "18"}


# ================================================================ full order-to-cash flow
async def test_order_to_cash_flow_posts_balanced_ledger(ctx):
    async with client(ctx) as c:
        bad = await c.post("/customers", json=scoped(ctx, name="Bad GSTIN", gstin="36AABCA1234F1X5"))
        assert bad.status_code == 422
        cust = await make_customer(c, ctx)
        assert cust["code"].startswith("CUST-") and cust["pan"] == "AABCA1234F"
        dup = await c.post("/customers", json=scoped(ctx, name="Duplicate", gstin="36AABCA1234F1Z5"))
        assert dup.status_code == 409

        rfq = await ok(await c.post("/rfqs", json=scoped(ctx, customer_id=cust["id"], rfq_date=str(TODAY), response_due_date=str(TODAY + timedelta(days=7)),
                                                         subject="Office setup", lines=[LAPTOP, MONITOR], submit=True)), 201)
        assert rfq["status"] == "open" and rfq["number"].startswith("RFQ-")
        quote = await ok(await c.post("/quotations", json=scoped(ctx, customer_id=cust["id"], rfq_id=rfq["id"], quote_date=str(TODAY), valid_until=str(TODAY + timedelta(days=15)),
                                                                 lines=[LAPTOP, MONITOR, INSTALL], freight_charges="5000")), 201)
        assert (await ok(await c.get(f"/rfqs/{rfq['id']}")))["status"] == "converted"
        # 5×50,000 −5% = 2,37,500 + 60,000 + 35,000 + freight 5,000 = 3,37,500 taxable; 18% intra-state
        assert quote["subtotal"] == "337500.00" and quote["cgst_total"] == "30375.00" and quote["sgst_total"] == "30375.00" and quote["igst_total"] == "0.00"
        assert quote["total"] == "398250.00"
        reject_no_reason = await c.post(f"/quotations/{quote['id']}/reject", json={})
        assert reject_no_reason.status_code == 409
        await ok(await c.post(f"/quotations/{quote['id']}/send"))
        await ok(await c.post(f"/quotations/{quote['id']}/accept"))

        so = await ok(await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], quotation_id=quote["id"], order_date=str(TODAY), expected_delivery_date=str(TODAY + timedelta(days=10)),
                                                                lines=[LAPTOP, MONITOR, INSTALL], confirm=True)), 201)
        assert so["status"] == "confirmed" and so["display_status"] == "confirmed"
        assert (await ok(await c.get(f"/quotations/{quote['id']}")))["status"] == "converted"
        again = await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], quotation_id=quote["id"], order_date=str(TODAY), lines=[LAPTOP]))
        assert again.status_code == 409, "a quotation converts only once"

        laptop_line = next(l for l in so["lines"] if l["item_name"] == "Laptop")
        too_many = await c.post("/delivery-challans", json=scoped(ctx, customer_id=cust["id"], sales_order_id=so["id"], challan_date=str(TODAY),
                                                                   lines=[{**LAPTOP, "quantity": "6", "source_line_id": laptop_line["id"]}]))
        assert too_many.status_code == 409
        dc = await ok(await c.post("/delivery-challans", json=scoped(ctx, customer_id=cust["id"], sales_order_id=so["id"], challan_date=str(TODAY), vehicle_number="TS09AB1234",
                                                                     distance_km=320, lines=[{**LAPTOP, "quantity": "3", "source_line_id": laptop_line["id"]}], issue=True)), 201)
        assert dc["status"] == "issued" and dc["invoice_status"] == "pending_invoice"
        so_after = await ok(await c.get(f"/sales-orders/{so['id']}"))
        assert so_after["display_status"] == "partially_fulfilled"
        assert next(l for l in so_after["lines"] if l["id"] == laptop_line["id"])["delivered_qty"] == "3"
        await ok(await c.post(f"/delivery-challans/{dc['id']}/dispatch"))
        deliveries = await ok(await c.get("/deliveries", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert len(deliveries) == 1 and deliveries[0]["status"] == "picked_up"
        await ok(await c.post(f"/deliveries/{deliveries[0]['id']}/status", json={"status": "delivered", "recipient_name": "Stores"}))
        assert (await ok(await c.get(f"/delivery-challans/{dc['id']}")))["status"] == "delivered"

        pre = await ok(await c.get("/invoices/prefill", params={"legal_entity_id": ctx["legal_entity_id"], "source_type": "delivery_challan", "source_id": dc["id"]}))
        assert pre["lines"][0]["max_quantity"] == "3"
        over = await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), source_type="delivery_challan", delivery_challan_id=dc["id"],
                                                    lines=[{**LAPTOP, "quantity": "4", "source_line_id": pre["lines"][0]["source_line_id"]}]))
        assert over.status_code == 409
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), source_type="delivery_challan", delivery_challan_id=dc["id"],
                                                             lines=[{**LAPTOP, "quantity": "3", "source_line_id": pre["lines"][0]["source_line_id"]}])), 201)
        # 3×50,000 −5% = 1,42,500 taxable + 18% = 1,68,150
        assert inv["status"] == "draft" and inv["taxable_total"] == "142500.00" and inv["total"] == "168150.00"
        assert inv["due_date"] == str(TODAY + timedelta(days=30)) and inv["sales_order_id"] == so["id"]
        dup_inv = await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), source_type="delivery_challan", delivery_challan_id=dc["id"],
                                                       lines=[{**LAPTOP, "quantity": "1", "source_line_id": pre["lines"][0]["source_line_id"]}]))
        assert dup_inv.status_code == 409, "challan quantity is fully reserved by the draft invoice"

        issued = await ok(await c.post(f"/invoices/{inv['id']}/issue", json={}))
        assert issued["status"] == "posted" and issued["journal_id"]
        assert await ledger_balance(ctx, "1100") == D("168150.00")
        assert await ledger_balance(ctx, "4000") == D("-142500.00")
        assert await ledger_balance(ctx, "2100") == D("-12825.00") and await ledger_balance(ctx, "2110") == D("-12825.00")
        assert (await ok(await c.get(f"/delivery-challans/{dc['id']}")))["invoice_status"] == "fully_invoiced"
        so_inv = await ok(await c.get(f"/sales-orders/{so['id']}"))
        assert next(l for l in so_inv["lines"] if l["id"] == laptop_line["id"])["invoiced_qty"] == "3"

        sent = await ok(await c.post(f"/invoices/{inv['id']}/send", json={"channel": "email"}))
        assert sent["display_status"] == "sent"

        # receipt: 1,00,000 to the invoice + 10,000 advance + 5,000 left unallocated
        r = await ok(await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="115000", payment_mode="neft",
                                                           settlement_account_id=ctx["bank_ledger"], reference="UTR1", advance_amount="10000",
                                                           allocations=[{"invoice_id": inv["id"], "amount": "100000"}])), 201)
        assert r["status"] == "draft"
        posted = await ok(await c.post(f"/receipts/{r['id']}/post"))
        assert posted["display_status"] == "partially_allocated" and posted["unallocated_amount"] == "5000.00"
        assert await ledger_balance(ctx, "1200") == D("115000.00")
        assert await ledger_balance(ctx, "2200") == D("-10000.00")
        assert await ledger_balance(ctx, "1100") == D("168150.00") - D("100000") - D("5000")
        inv_now = await ok(await c.get(f"/invoices/{inv['id']}"))
        assert inv_now["status"] == "partially_paid" and inv_now["balance_due"] == "68150.00" and inv_now["receipts"][0]["amount"] == "100000.00"

        # apply the unallocated 5,000 and the 10,000 advance to the invoice later
        applied = await ok(await c.post(f"/receipts/{r['id']}/allocate", json={"allocations": [{"invoice_id": inv["id"], "amount": "15000"}]}))
        assert applied["display_status"] == "allocated"
        assert await ledger_balance(ctx, "2200") == D("0")
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["balance_due"] == "53150.00"

        # credit note for 1 laptop returned, allocated to the invoice
        inv_line = inv_now["lines"][0]
        cn = await ok(await c.post("/credit-notes", json=scoped(ctx, customer_id=cust["id"], invoice_id=inv["id"], credit_date=str(TODAY), reason_code="sales_return",
                                                                lines=[{**LAPTOP, "quantity": "1", "source_line_id": inv_line["id"]}], allocation_mode="allocate")), 201)
        assert cn["amount"] == "56050.00"
        too_much = await c.post(f"/credit-notes/{cn['id']}/issue")
        assert too_much.status_code == 409, "allocation larger than the invoice balance is refused"
        cn2 = await ok(await c.post("/credit-notes", json=scoped(ctx, customer_id=cust["id"], invoice_id=inv["id"], credit_date=str(TODAY), reason_code="price_adjustment",
                                                                 amount="5900", allocation_mode="allocate")), 201)
        cn2 = await ok(await c.post(f"/credit-notes/{cn2['id']}/issue"))
        assert cn2["display_status"] == "allocated"
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["balance_due"] == "47250.00"

        cancel_paid = await c.post(f"/invoices/{inv['id']}/void", json={"reason": "wrong customer"})
        assert cancel_paid.status_code == 409, "invoices with receipts cannot be cancelled"

        # reports
        stmt = await ok(await c.get("/statements", params={"legal_entity_id": ctx["legal_entity_id"], "customer_id": cust["id"], "from": str(TODAY - timedelta(days=30)), "to": str(TODAY)}))
        assert stmt["closing_balance"] == str(D("168150.00") - D("115000.00") - D("5900.00")) + ""
        recv = await ok(await c.get("/receivables", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert recv["total"] == "47250.00"
        dash = await ok(await c.get("/dashboard/overview", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert dash["kpis"]["outstanding"]["value"] == "47250.00"
        for path in ("projections/orders", "projections/revenue", "projections/collections", "collection-queue", "receivables/trend", "receivables/ageing-movement"):
            await ok(await c.get(f"/{path}", params={"legal_entity_id": ctx["legal_entity_id"]}))
        gstr1 = await ok(await c.get("/gstr1", params={"legal_entity_id": ctx["legal_entity_id"], "period": TODAY.strftime("%Y-%m")}))
        assert gstr1["section_summary"]["B2B"]["count"] == 1 and gstr1["section_summary"]["CDNR"]["count"] == 1

        # e-way bill from the invoice (value > 50,000), cancelling the invoice is blocked while it is active
        ewb = await ok(await c.post("/eway-bills", json=scoped(ctx, source_type="invoice", invoice_id=inv["id"], distance_km=320, vehicle_number="TS09AB1234", generate=True)), 201)
        assert ewb["status"] == "generated" and len(ewb["ewb_number"]) == 12 and ewb["display_status"] in {"active", "expiring"}
        assert ewb["cgst_amount"] == "12825.00"
        await ok(await c.post(f"/eway-bills/{ewb['id']}/vehicle", json={"vehicle_number": "TS09CD5678", "location": "Warangal"}))
        detail = await ok(await c.get(f"/eway-bills/{ewb['id']}"))
        assert len(detail["vehicle_updates"]) == 2
        await ok(await c.post(f"/eway-bills/{ewb['id']}/cancel", json={"reason": "Vehicle breakdown"}))
    await assert_journals_balanced(ctx)


async def test_inter_state_invoice_uses_igst_tcs_and_round_off(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx, name="Bengaluru Buyer", gstin="29AACCX9876K1Z2")
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), tcs_rate="0.1",
                                                             lines=[{"item_name": "Widget", "hsn_sac": "8471", "quantity": "3", "unit_price": "33.33", "tax_rate": "18"}])), 201)
        assert inv["supply_type"] == "inter" and inv["place_of_supply"] == "29"
        assert inv["cgst_total"] == "0.00" and inv["igst_total"] == "18.00" and inv["taxable_total"] == "99.99"
        assert inv["tcs_amount"] == "0.12" and inv["total"] == "118.00" and inv["round_off"] == "-0.11"
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        assert await ledger_balance(ctx, "2120") == D("-18.00")
        assert await ledger_balance(ctx, "2140") == D("-0.12")
        assert await ledger_balance(ctx, "4000") == D("-99.88")
        assert await ledger_balance(ctx, "1100") == D("118.00")
    await assert_journals_balanced(ctx)


async def test_charge_tax_rates_are_persisted(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        body = scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), freight_charges="1000", freight_tax_rate="5", lines=[INSTALL])
        inv = await ok(await c.post("/invoices", json=body), 201)
        assert inv["freight_tax_rate"] == "5.00" and inv["cgst_total"] == str(D("3150.00") + D("25.00"))
        edited = await ok(await c.put(f"/invoices/{inv['id']}", json={**body, "freight_charges": "2000"}))
        assert edited["freight_tax_rate"] == "5.00" and edited["cgst_total"] == "3200.00"


async def test_cancel_invoice_reverses_ledger_and_releases_order_quantity(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        so = await ok(await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], order_date=str(TODAY), lines=[MONITOR], confirm=True)), 201)
        pre = await ok(await c.get("/invoices/prefill", params={"legal_entity_id": ctx["legal_entity_id"], "source_type": "sales_order", "source_id": so["id"]}))
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), source_type="sales_order", sales_order_id=so["id"],
                                                             lines=[{**MONITOR, "source_line_id": pre["lines"][0]["source_line_id"]}])), 201)
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        assert (await ok(await c.get(f"/sales-orders/{so['id']}")))["display_status"] == "invoiced"
        assert (await c.post(f"/invoices/{inv['id']}/void", json={"reason": "x"})).status_code == 422
        void = await ok(await c.post(f"/invoices/{inv['id']}/void", json={"reason": "Raised in error"}))
        assert void["display_status"] == "cancelled" and void["balance_due"] == "0.00"
        assert await ledger_balance(ctx, "1100") == D("0") and await ledger_balance(ctx, "4000") == D("0")
        so_after = await ok(await c.get(f"/sales-orders/{so['id']}"))
        assert so_after["lines"][0]["invoiced_qty"] == "0" and so_after["display_status"] in {"confirmed", "pending_fulfilment"}
    await assert_journals_balanced(ctx)


async def test_receipt_void_reverses_allocation(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        r = await ok(await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="41300", payment_mode="cash",
                                                           settlement_account_id=ctx["cash_ledger"], allocations=[{"invoice_id": inv["id"], "amount": "41300"}])), 201)
        await ok(await c.post(f"/receipts/{r['id']}/post"))
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["status"] == "paid"
        wrong_kind = await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="10", payment_mode="neft",
                                                          settlement_account_id=ctx["cash_ledger"], reference="U1"))
        assert wrong_kind.status_code == 409, "bank modes must settle to a bank account"
        await ok(await c.post(f"/receipts/{r['id']}/void", json={"reason": "Cheque bounced"}))
        inv_after = await ok(await c.get(f"/invoices/{inv['id']}"))
        assert inv_after["status"] == "posted" and inv_after["balance_due"] == "41300.00"
        assert await ledger_balance(ctx, "1210") == D("0") and await ledger_balance(ctx, "1100") == D("41300.00")
    await assert_journals_balanced(ctx)


async def test_void_receipt_reverses_later_advance_application(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        r = await ok(await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="10000", payment_mode="neft",
                                                           settlement_account_id=ctx["bank_ledger"], reference="ADV1", advance_amount="10000")), 201)
        await ok(await c.post(f"/receipts/{r['id']}/post"))
        await ok(await c.post(f"/receipts/{r['id']}/allocate", json={"allocations": [{"invoice_id": inv["id"], "amount": "10000"}]}))
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["balance_due"] == "31300.00"
        await ok(await c.post(f"/receipts/{r['id']}/void", json={"reason": "Wrong customer"}))
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["balance_due"] == "41300.00"
        for code in ("1200", "2200"):
            assert await ledger_balance(ctx, code) == D("0"), code
        assert await ledger_balance(ctx, "1100") == D("41300.00")
    await assert_journals_balanced(ctx)


async def test_challan_cancel_and_return_restore_order_progress(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        so = await ok(await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], order_date=str(TODAY), lines=[MONITOR], confirm=True)), 201)
        line_id = so["lines"][0]["id"]
        dc = await ok(await c.post("/delivery-challans", json=scoped(ctx, customer_id=cust["id"], sales_order_id=so["id"], challan_date=str(TODAY),
                                                                     lines=[{**MONITOR, "source_line_id": line_id}], issue=True)), 201)
        assert (await ok(await c.get(f"/sales-orders/{so['id']}")))["fulfilment_pct"] == 100.0
        returned = await ok(await c.post(f"/delivery-challans/{dc['id']}/return", json={"lines": [{"line_id": dc["lines"][0]["id"], "quantity": "2"}], "note": "Damaged"}))
        assert returned["status"] == "partially_delivered"
        assert (await ok(await c.get(f"/sales-orders/{so['id']}")))["lines"][0]["delivered_qty"] == "3"
        await ok(await c.post(f"/delivery-challans/{dc['id']}/cancel"))
        assert (await ok(await c.get(f"/sales-orders/{so['id']}")))["lines"][0]["delivered_qty"] == "0"
        cancel_so = await c.post(f"/sales-orders/{so['id']}/cancel", json={"reason": "Customer withdrew"})
        assert cancel_so.status_code == 200


async def test_service_completion_flow_and_invoice(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        svc = {"item_name": "GST Registration", "hsn_sac": "998231", "unit": "LS", "quantity": "1", "unit_price": "25000", "tax_rate": "18"}
        so = await ok(await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], order_date=str(TODAY), lines=[svc], confirm=True)), 201)
        sc = await ok(await c.post("/service-completions", json=scoped(ctx, customer_id=cust["id"], sales_order_id=so["id"], service_name="GST Registration",
                                                                        planned_completion_date=str(TODAY + timedelta(days=5)), milestones=[{"name": "Filing"}, {"name": "Certificate"}],
                                                                        lines=[{**svc, "source_line_id": so["lines"][0]["id"]}])), 201)
        assert sc["billing_readiness"] == "not_ready"
        assert (await c.post(f"/service-completions/{sc['id']}/complete")).status_code == 409
        for m in (await ok(await c.get(f"/service-completions/{sc['id']}")))["milestones"]:
            await ok(await c.post(f"/service-completions/{sc['id']}/milestones/{m['id']}", json={"status": "completed"}))
        done = await ok(await c.post(f"/service-completions/{sc['id']}/complete"))
        assert done["status"] == "completed" and done["billing_readiness"] == "ready"
        cert = await ok(await c.post(f"/service-completions/{sc['id']}/certificate"))
        assert cert["certificate_number"].startswith("SCC-")
        pre = await ok(await c.get("/invoices/prefill", params={"legal_entity_id": ctx["legal_entity_id"], "source_type": "service_completion", "source_id": sc["id"]}))
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), source_type="service_completion", service_completion_id=sc["id"],
                                                             lines=[{**svc, "source_line_id": pre["lines"][0]["source_line_id"]}])), 201)
        assert inv["sales_order_id"] == so["id"]
        assert (await ok(await c.get(f"/service-completions/{sc['id']}")))["invoice_status"] == "invoiced"
        assert (await ok(await c.get(f"/sales-orders/{so['id']}")))["display_status"] == "invoiced"


async def test_collections_follow_up_promise_and_reminders(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        no_mail = await make_customer(c, ctx, name="No Email Co", gstin="27AABCS6789J1Z2", email=None)
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY - timedelta(days=60)), due_date=str(TODAY - timedelta(days=30)), lines=[INSTALL])), 201)
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        inv2 = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=no_mail["id"], invoice_date=str(TODAY - timedelta(days=45)), due_date=str(TODAY - timedelta(days=15)), lines=[MONITOR])), 201)
        await ok(await c.post(f"/invoices/{inv2['id']}/issue"))

        fu = await ok(await c.post("/follow-ups", json=scoped(ctx, customer_id=cust["id"], invoice_ids=[inv["id"]], scheduled_at=f"{TODAY}T10:00:00+05:30", channel="call",
                                                              assigned_to="Ramesh Kumar", note="Discuss payment", expected_collection="41300")), 201)
        assert fu["status"] == "scheduled"
        done = await ok(await c.post(f"/follow-ups/{fu['id']}/complete", json={"outcome": "promise_to_pay", "promise_amount": "20000", "promise_date": str(TODAY + timedelta(days=3)),
                                                                              "next_follow_up_at": f"{TODAY + timedelta(days=4)}T11:00:00+05:30"}))
        assert done["status"] == "completed"
        follow_ups = await ok(await c.get("/follow-ups", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert len(follow_ups) == 2, "completing with a next follow-up schedules it"
        promises = await ok(await c.get("/promises", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert len(promises) == 1 and promises[0]["display_status"] == "upcoming"

        r = await ok(await c.post("/receipts", json=scoped(ctx, customer_id=cust["id"], receipt_date=str(TODAY), amount="20000", payment_mode="upi", settlement_account_id=ctx["bank_ledger"],
                                                           reference="UPI1", allocations=[{"invoice_id": inv["id"], "amount": "20000"}])), 201)
        await ok(await c.post(f"/receipts/{r['id']}/post"))
        promises = await ok(await c.get("/promises", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert promises[0]["display_status"] == "fulfilled" and promises[0]["received_amount"] == "20000.00"

        bulk = await ok(await c.post("/reminders/bulk-overdue", json=scoped(ctx)), 201)
        assert len(bulk) == 2
        sent = await ok(await c.post("/reminders/run-due", params={"legal_entity_id": ctx["legal_entity_id"]}))
        statuses = {s["customer_id"]: s["status"] for s in sent}
        assert statuses[cust["id"]] == "sent" and statuses[no_mail["id"]] == "failed"
        failed = next(s for s in sent if s["status"] == "failed")
        assert "email" in failed["failure_reason"]
        await ok(await c.post(f"/reminders/{failed['id']}/escalate", json={"note": "Escalate to sales head"}))
        queue = await ok(await c.get("/collection-queue", params={"legal_entity_id": ctx["legal_entity_id"]}))
        assert {q["customer_id"] for q in queue} == {cust["id"], no_mail["id"]}
        assert all(q["overdue"] != "0.00" for q in queue)
        inv_detail = await ok(await c.get(f"/invoices/{inv['id']}"))
        assert any(a["title"] == "Reminder" for a in inv_detail["activities"])


async def test_gstr1_prepare_validate_file_locks_period(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        last_month_end = TODAY.replace(day=1) - timedelta(days=1)
        period = last_month_end.strftime("%Y-%m")
        inv = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(last_month_end), lines=[LAPTOP])), 201)
        await ok(await c.post(f"/invoices/{inv['id']}/issue"))
        body = scoped(ctx, return_period=period)
        assert (await c.post("/gstr1/validate", json=body)).status_code == 409, "must prepare first"
        prepared = await ok(await c.post("/gstr1/prepare", json=body))
        assert prepared["status"] == "prepared" and prepared["totals"]["documents"] == 1
        validated = await ok(await c.post("/gstr1/validate", json=body))
        assert validated["status"] == "validated"
        exported = await ok(await c.get("/gstr1/export", params={"legal_entity_id": ctx["legal_entity_id"], "period": period}))
        assert exported["b2b"][0]["ctin"] == "36AABCA1234F1Z5" and exported["fp"] == last_month_end.strftime("%m%Y")
        early = await c.post("/gstr1/filed", json={**body, "filed_on": str(last_month_end), "arn": "AA3609251234567"})
        assert early.status_code == 409
        filed = await ok(await c.post("/gstr1/filed", json={**body, "filed_on": str(TODAY), "arn": "AA3609251234567"}))
        assert filed["status"] == "filed"
        assert (await ok(await c.get(f"/invoices/{inv['id']}")))["gst_status"] == "filed"
        assert (await c.post(f"/invoices/{inv['id']}/void", json={"reason": "Raised in error"})).status_code == 409
        late = await ok(await c.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(last_month_end), lines=[MONITOR])), 201)
        assert (await c.post(f"/invoices/{late['id']}/issue")).status_code == 409, "cannot issue into a filed return period"


async def test_permissions_and_entity_scope_are_enforced(ctx):
    async with SessionLocal() as s:
        viewer = SecurityUser(organisation_id=ctx["organisation_id"], external_subject=f"viewer-{uuid.uuid4().hex[:8]}", display_name="Viewer", active=True)
        role = SecurityRole(organisation_id=ctx["organisation_id"], code=f"billing-clerk-{uuid.uuid4().hex[:6]}", name="Billing Clerk", active=True)
        s.add_all([viewer, role])
        await s.flush()
        for code in ("billing.view", "billing.manage"):
            perm = await s.scalar(select(SecurityPermission).where(SecurityPermission.code == code))
            s.add(RolePermission(role_id=role.id, permission_id=perm.id))
        s.add(UserRoleAssignment(user_id=viewer.id, role_id=role.id, legal_entity_id=None, active=True))
        await s.commit()
        viewer_subject = viewer.external_subject
    async with client(ctx) as admin, client(ctx, viewer_subject) as clerk:
        cust = await make_customer(admin, ctx)
        inv = await ok(await clerk.post("/invoices", json=scoped(ctx, customer_id=cust["id"], invoice_date=str(TODAY), lines=[INSTALL])), 201)
        denied = await clerk.post(f"/invoices/{inv['id']}/issue")
        assert denied.status_code == 403 and denied.json()["error"]["details"]["permission"] == "billing.post"
        assert (await clerk.post(f"/invoices/{inv['id']}/void", json={"reason": "not allowed"})).status_code == 403
        await ok(await admin.post(f"/invoices/{inv['id']}/issue"))
        anon = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/billing")
        async with anon:
            assert (await anon.get("/customers", params={"legal_entity_id": ctx["legal_entity_id"]})).status_code == 401

    other_subject = f"it-{uuid.uuid4().hex[:10]}"
    async with SessionLocal() as s:
        other = await bootstrap_entity(s, org_name=f"Other {other_subject}", subject=other_subject)
    async with client(other) as outsider:
        assert (await outsider.get(f"/invoices/{inv['id']}")).status_code == 403
        assert (await outsider.get("/customers", params={"legal_entity_id": ctx["legal_entity_id"]})).status_code == 403


async def test_attachment_upload_download_and_delete(ctx):
    import base64
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        body = scoped(ctx, document_type="customer", document_id=cust["id"], file_name="kyc.pdf", content_type="application/pdf",
                      content_base64=base64.b64encode(b"%PDF-1.4 kyc").decode())
        att = await ok(await c.post("/attachments", json=body), 201)
        dl = await c.get(f"/attachments/{att['id']}/download")
        assert dl.status_code == 200 and dl.content == b"%PDF-1.4 kyc" and "kyc.pdf" in dl.headers["content-disposition"]
        assert (await c.post("/attachments", json={**body, "file_name": "run.exe"})).status_code == 422
        # a non-ASCII file name downloads (RFC 5987 filename*) instead of failing the latin-1 header with a 500
        uni = await ok(await c.post("/attachments", json={**body, "file_name": "बिल ₹ note.pdf"}), 201)
        dl = await c.get(f"/attachments/{uni['id']}/download")
        assert dl.status_code == 200 and dl.content == b"%PDF-1.4 kyc" and "filename*=UTF-8''" in dl.headers["content-disposition"]
        assert (await c.delete(f"/attachments/{att['id']}")).status_code == 204
        assert (await c.get(f"/attachments/{att['id']}/download")).status_code == 404


async def test_attachments_refuse_another_tenant(ctx):
    """Another organisation's user can neither download nor delete an attachment by id; the owner still can."""
    import base64
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.api.billing import _own_attachment
    async with client(ctx) as c:
        cust = await make_customer(c, ctx)
        body = scoped(ctx, document_type="customer", document_id=cust["id"], file_name="kyc.pdf", content_type="application/pdf",
                      content_base64=base64.b64encode(b"%PDF-1.4 secret").decode())
        att = await ok(await c.post("/attachments", json=body), 201)
    other_subject = f"it-{uuid.uuid4().hex[:10]}"
    async with SessionLocal() as s:
        other = await bootstrap_entity(s, org_name=f"Other {other_subject}", subject=other_subject)
    async with client(other) as outsider:
        dl = await outsider.get(f"/attachments/{att['id']}/download")
        assert dl.status_code in (403, 404) and b"secret" not in dl.content
        assert (await outsider.delete(f"/attachments/{att['id']}")).status_code in (403, 404)
        outsider.headers.pop("X-Legal-Entity-Id")  # no entity header: the attachment's own entity is checked against the outsider's access
        assert (await outsider.get(f"/attachments/{att['id']}/download")).status_code in (403, 404)
        assert (await outsider.delete(f"/attachments/{att['id']}")).status_code in (403, 404)
    async with client(ctx) as c:
        dl = await c.get(f"/attachments/{att['id']}/download")
        assert dl.status_code == 200 and dl.content == b"%PDF-1.4 secret"
    # route-level guard (behind the middleware): an attachment of another legal entity is reported as missing
    with pytest.raises(HTTPException) as err:
        _own_attachment(SimpleNamespace(legal_entity_id=ctx["legal_entity_id"]), other["legal_entity_id"])
    assert err.value.status_code == 404
    assert _own_attachment(SimpleNamespace(legal_entity_id=ctx["legal_entity_id"]), ctx["legal_entity_id"]).legal_entity_id == ctx["legal_entity_id"]


async def test_credit_limit_blocks_confirmation_unless_overridden(ctx):
    async with client(ctx) as c:
        cust = await make_customer(c, ctx, credit_limit="100000")
        so = await ok(await c.post("/sales-orders", json=scoped(ctx, customer_id=cust["id"], order_date=str(TODAY), lines=[LAPTOP])), 201)
        blocked = await c.post(f"/sales-orders/{so['id']}/confirm", json={})
        assert blocked.status_code == 409 and "Credit limit" in blocked.json()["error"]["message"]
        confirmed = await ok(await c.post(f"/sales-orders/{so['id']}/confirm", json={"override_credit_limit": True}))
        assert confirmed["status"] == "confirmed"
