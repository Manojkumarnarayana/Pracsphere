from datetime import UTC, datetime

from app.db.base import is_object_id
from fastapi import HTTPException

from app.modules.devops.service import serialize
from app.db import query as q
from app.db.engine import current_pg
from app.db.tables.account_360 import billing_invoices
from app.db.tables.accounting_journals import credit_notes, posted_invoices
from app.db.tables.finance_posting import finance_posting_events, tax_jurisdiction_rules


async def upsert_tax_rule(payload, actor_id: str):
    pg = await current_pg()
    if payload.supply_type == "intra_state":
        if payload.igst_rate != 0:
            raise ValueError("Intra-state GST rule should not carry IGST")
    elif payload.supply_type == "inter_state":
        if payload.cgst_rate != 0 or payload.sgst_rate != 0:
            raise ValueError("Inter-state GST rule should not carry CGST/SGST")

    now = datetime.now(UTC)

    await q.upsert(pg, tax_jurisdiction_rules, match={
            "key": payload.key.upper(),
        }, set_={
                **payload.model_dump(),
                "key": payload.key.upper(),
                "updated_by": actor_id,
                "updated_at": now,
            }, set_on_insert={
                "created_by": actor_id,
                "created_at": now,
            })

    return serialize(
        await q.get(pg, tax_jurisdiction_rules, tax_jurisdiction_rules.c.key == payload.key.upper())
    ) or {}


async def post_invoice(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.invoice_id):
        raise HTTPException(status_code=404, detail="Invoice not found")

    invoice = await q.get(pg, billing_invoices, billing_invoices.c.id == str(payload.invoice_id))

    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if str(invoice.get("state", "")).lower() not in {
        "draft",
        "approved",
        "open",
    }:
        raise HTTPException(
            status_code=409,
            detail="Invoice is not in a postable state",
        )

    tax_rule = None

    if payload.tax_rule_key:
        tax_rule = await q.get(pg, tax_jurisdiction_rules, tax_jurisdiction_rules.c.key == payload.tax_rule_key.upper(), tax_jurisdiction_rules.c.active == True)

        if tax_rule is None:
            raise HTTPException(status_code=404, detail="Tax jurisdiction rule not found")

    subtotal = float(invoice.get("subtotal", 0) or 0)

    cgst = 0.0
    sgst = 0.0
    igst = 0.0

    if tax_rule:
        cgst = subtotal * float(tax_rule.get("cgst_rate", 0) or 0) / 100.0
        sgst = subtotal * float(tax_rule.get("sgst_rate", 0) or 0) / 100.0
        igst = subtotal * float(tax_rule.get("igst_rate", 0) or 0) / 100.0

    total_tax = cgst + sgst + igst
    total_amount = subtotal + total_tax
    now = datetime.now(UTC)

    existing = await q.get(pg, posted_invoices, posted_invoices.c.invoice_id == payload.invoice_id)

    if existing:
        return serialize(existing) or {}

    posting = await q.insert(pg, posted_invoices, {
            "invoice_id": payload.invoice_id,
            "customer_organization_id": invoice.get("customer_organization_id"),
            "currency": invoice.get("currency", "INR"),
            "subtotal": subtotal,
            "tax_rule_key": tax_rule.get("key") if tax_rule else None,
            "cgst_amount": cgst,
            "sgst_amount": sgst,
            "igst_amount": igst,
            "tax_amount": total_tax,
            "total_amount": total_amount,
            "state": "posted",
            "posted_by": actor_id,
            "posted_at": now,
            "created_at": now,
        })

    await q.update_one(pg, billing_invoices, billing_invoices.c.id == str(invoice["_id"]), set_={
                "state": "posted",
                "cgst_amount": cgst,
                "sgst_amount": sgst,
                "igst_amount": igst,
                "tax_amount": total_tax,
                "total_amount": total_amount,
                "posted_at": now,
                "updated_at": now,
            })

    await q.insert(pg, finance_posting_events, {
            "event_type": "invoice.posted",
            "invoice_id": payload.invoice_id,
            "posted_invoice_id": str(posting["_id"]),
            "created_by": actor_id,
            "created_at": now,
        })

    return serialize(
        await q.get(pg, posted_invoices, posted_invoices.c.id == str(posting["_id"]))
    ) or {}


async def create_credit_note(payload, actor_id: str):
    pg = await current_pg()
    if not is_object_id(payload.invoice_id):
        raise HTTPException(status_code=404, detail="Invoice not found")

    invoice = await q.get(pg, billing_invoices, billing_invoices.c.id == str(payload.invoice_id))

    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")

    invoice_total = float(invoice.get("total_amount", 0) or 0)

    if payload.amount > invoice_total:
        raise ValueError("Credit note cannot exceed invoice total")

    now = datetime.now(UTC)

    result = await q.insert(pg, credit_notes, {
            "invoice_id": payload.invoice_id,
            "customer_organization_id": invoice.get("customer_organization_id"),
            "currency": invoice.get("currency", "INR"),
            "amount": payload.amount,
            "reason": payload.reason,
            "state": "issued",
            "created_by": actor_id,
            "created_at": now,
        })

    await q.insert(pg, finance_posting_events, {
            "event_type": "credit_note.issued",
            "invoice_id": payload.invoice_id,
            "credit_note_id": str(result["_id"]),
            "amount": payload.amount,
            "created_by": actor_id,
            "created_at": now,
        })

    return serialize(
        await q.get(pg, credit_notes, credit_notes.c.id == str(result["_id"]))
    ) or {}

