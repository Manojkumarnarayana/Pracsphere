from app.modules.pulse.source_resolver import resolve_source_document


def test_invoice_source_resolves_to_billing_invoice_screen():
    resolved = resolve_source_document("billing.invoice", "inv-123")

    assert resolved["source_resolved"] is True
    assert resolved["source_label"] == "Billing invoice"
    assert resolved["source_app"] == "billing"
    assert resolved["source_route"] == "/billing/?tab=invoices&source_id=inv-123"


def test_payables_and_asset_sources_route_to_correct_modules():
    bill = resolve_source_document("payables.bill", "bill-1")
    depreciation = resolve_source_document("assets.depreciation_run", "run-1")

    assert bill["source_route"] == "/payables/?tab=bills&source_id=bill-1"
    assert depreciation["source_route"] == "/assets/?tab=depreciation&source_id=run-1"


def test_manual_journal_resolves_to_ledger_history():
    resolved = resolve_source_document("manual", "MANUAL-2026-10")

    assert resolved["source_route"] == "/ledger/?tab=journals&source_id=MANUAL-2026-10"


def test_unknown_source_type_remains_visible_without_fake_route():
    resolved = resolve_source_document("custom.integration", "external-42")

    assert resolved == {
        "source_label": "custom.integration",
        "source_app": None,
        "source_route": None,
        "source_resolved": False,
    }
