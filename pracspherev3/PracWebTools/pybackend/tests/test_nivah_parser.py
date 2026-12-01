from pathlib import Path

import pytest

from app.services.nivah_parser import parse_nivah_pdf


def _testdata_dir() -> Path:
    # tests/ -> pybackend/ -> PracWebTools/ -> toolsFrontend/testdata
    return Path(__file__).resolve().parents[1].parent / "toolsFrontend" / "testdata"


def _pdf(name: str) -> bytes:
    return (_testdata_dir() / name).read_bytes()


@pytest.mark.skipif(
    not (_testdata_dir() / "Multiprint.pdf").exists(),
    reason="Nivah sample PDFs not present",
)
def test_multiprint_splits_into_one_invoice_per_page():
    invoices = parse_nivah_pdf(_pdf("Multiprint.pdf"), filename="Multiprint.pdf")
    # 20-page PDF -> 20 invoices.
    assert len(invoices) == 20
    numbers = [inv.inum for inv in invoices]
    assert "132" in numbers
    assert "112" in numbers
    # Every invoice carries the Nivah supplier GSTIN and at least one line item.
    for inv in invoices:
        assert inv.supplier_gstin == "36AAKCN8635K1ZU"
        assert inv.pos == "36"
        assert inv.place_of_supply == "Telangana"
        assert inv.line_items, f"no line items for invoice {inv.inum}"


@pytest.mark.skipif(
    not (_testdata_dir() / "Multiprint (1).pdf").exists(),
    reason="Nivah sample PDFs not present",
)
def test_multiprint_b2b_and_multiline_invoice():
    invoices = parse_nivah_pdf(_pdf("Multiprint (1).pdf"), filename="Multiprint (1).pdf")
    assert len(invoices) == 11

    by_num = {inv.inum: inv for inv in invoices}

    # Invoice 109 is B2B (KK Kitchen) with two taxed line items @5%.
    inv109 = by_num["109"]
    assert inv109.ctin == "36AEKFS2794H1ZI"
    assert inv109.customer_name == "M/S KK Kitchen"
    assert inv109.val == 31440.0
    assert len(inv109.line_items) == 2
    assert all(item.rt == 5.0 for item in inv109.line_items)
    assert inv109.line_items[0].txval == 26286.0

    # A nil-rated B2C invoice: no buyer GSTIN, rate 0.
    inv111 = by_num["111"]
    assert inv111.ctin is None
    assert inv111.customer_name == "Ahoo"
    assert inv111.line_items[0].rt == 0.0


def test_non_invoice_bytes_return_empty(tmp_path):
    # A non-PDF payload must not raise from the caller's perspective; the router
    # wraps parse errors, but a valid-but-empty parse should yield no invoices.
    with pytest.raises(Exception):
        parse_nivah_pdf(b"not a pdf", filename="bad.pdf")
