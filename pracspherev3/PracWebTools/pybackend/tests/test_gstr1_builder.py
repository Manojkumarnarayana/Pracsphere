import json
from pathlib import Path

from app.models.phoenix_invoice import PhoenixLineItem
from app.services.gstr1_builder import (
    _apply_tally_qty,
    _extract_hsn_taxable_breakdown,
    _extract_rate_tax_totals,
    _extract_tally_hsn_summary,
    _extract_tally_line_qty,
    _extract_tally_line_uqc,
    _find_all_distinct_gst_rates,
    _find_tally_total,
    _reconstruct_mixed_rate_line_items,
    build_gstr1_return,
    gstr1_from_sample_json,
)


def _sample_path() -> Path:
    return (
        Path(__file__).resolve().parents[3]
        / "testdata"
        / "phoeonix"
        / "36AANCP4627L1ZV_GSTR1_DEC-2025_09012026_174504.json"
    )


def test_build_gstr1_b2b_and_cdnr_from_sample():
    data = json.loads(_sample_path().read_text(encoding="utf-8"))
    invoices = gstr1_from_sample_json(data)
    result = build_gstr1_return(data["gstin"], data["fp"], invoices)

    assert result.gstin == data["gstin"]
    assert result.fp == data["fp"]
    assert len(result.b2b) == len(data["b2b"])
    assert len(result.cdnr) == len(data["cdnr"])

    expected_inv_count = sum(len(entry["inv"]) for entry in data["b2b"])
    actual_inv_count = sum(len(entry.inv) for entry in result.b2b)
    assert actual_inv_count == expected_inv_count

    first_expected = data["b2b"][0]["inv"][0]
    first_ctin = data["b2b"][0]["ctin"]
    first_actual = next(entry for entry in result.b2b if entry.ctin == first_ctin).inv[0]
    assert first_actual.inum == first_expected["inum"]
    assert first_actual.val == first_expected["val"]
    assert first_actual.itms[0].itm_det.txval == first_expected["itms"][0]["itm_det"]["txval"]


def test_build_gstr1_doc_issue():
    data = json.loads(_sample_path().read_text(encoding="utf-8"))
    invoices = gstr1_from_sample_json(data)
    result = build_gstr1_return(data["gstin"], data["fp"], invoices)

    assert len(result.doc_issue.doc_det) == 2
    assert result.doc_issue.doc_det[0].doc_num == 1
    assert result.doc_issue.doc_det[0].docs[0].from_ == "PPL/25-26/135"
    assert result.doc_issue.doc_det[1].doc_num == 5


def test_hsn_aggregation():
    from app.models.phoenix_invoice import PhoenixInvoice

    invoice = PhoenixInvoice(
        document_type="invoice",
        ctin="29AJBPC2257P1ZZ",
        inum="PPL/25-26/135",
        idt="08-12-2025",
        val=29613,
        pos="29",
        supplier_gstin="36AANCP4627L1ZV",
        line_items=[
            PhoenixLineItem(
                hsn_sc="39269099",
                qty=100,
                uqc="NOS",
                desc="Bottles",
                txval=28203,
                rt=5,
                iamt=1410.15,
            )
        ],
    )
    result = build_gstr1_return("36AANCP4627L1ZV", "122025", [invoice])
    assert len(result.hsn.hsn_b2b) == 1
    assert result.hsn.hsn_b2b[0].hsn_sc == "39269099"
    assert result.hsn.hsn_b2b[0].txval == 28203
    assert result.hsn.hsn_b2b[0].qty == 100


def test_find_tally_total_prefers_last_total_over_earlier_ones():
    """An invoice whose text mentions "total" more than once before the real
    grand total (e.g. a taxable-value summary, or a packing/rounding charge)
    must not have that earlier figure mistaken for the invoice value."""
    text = (
        "Description  HSN  Qty  Rate  Taxable Value\n"
        "Widget  39269099  100  1296.00  129600.00\n"
        "Total Taxable Value: 129600.00\n"
        "Packing Charges @5% Total: 136080.00\n"
        "IGST @18%: 23328.00\n"
        "Grand Total: 152928.00\n"
    )
    assert _find_tally_total(text) == 152928.00


def test_find_tally_total_falls_back_to_single_total_mention():
    text = "Some invoice preamble text.\nTotal Amount: 5000.00\n"
    assert _find_tally_total(text) == 5000.00


def test_find_tally_total_prefers_rupee_marked_total_over_unmarked_one():
    """Real Phoenix invoices print the true grand total as "Total <qty> Nos
    ₹ <amount>". A page-carried-forward or running subtotal can print the same
    "Total <qty> Nos <amount>" shape without the ₹ marker — that must lose to
    the ₹-marked total even when it appears later in the text."""
    text = (
        "1 Widget 39269099 100.000 Nos 1296.00 Nos 129,600.00\n"
        "Total 100.000 Nos ₹ 152,928.00\n"
        "--- page 2 (carried forward) ---\n"
        "Total 100.000 Nos 136,080.00\n"
        "HSN/SAC Taxable IGST Total\n"
        "Total 129,600.00 23,328.00 23,328.00\n"
    )
    assert _find_tally_total(text) == 152928.00


def test_find_tally_total_accepts_non_nos_unit():
    """Some invoices use "pcs" instead of "Nos" as the unit label — the total
    line must still be found rather than falling through to a fallback that
    grabs the quantity figure instead of the amount after the unit word."""
    text = "1 Widget 39233090 100.00 pcs 10.00 pcs 1,000.00\nTotal 100.00 pcs ₹ 1,180.00\n"
    assert _find_tally_total(text) == 1180.00


def test_extract_tally_line_qty_reads_non_nos_unit():
    """Goods lines can use any unit ("pcs", "KGS", …), not just "Nos". The unit
    word must not be hardcoded, or the quantity silently comes back 0 (this is
    exactly why the Sai Drishti "pcs" invoice showed Qty 0 in the grid)."""
    text = (
        "1 125Ml Round Classic feeding Bottles-Bulk 40149030 6,768.00 pcs 16.50 pcs 1,11,672.00\n"
        "2 250Ml Round Classic feeding Bottles-Bulk 40149030 1,100.00 pcs 19.50 pcs 21,450.00\n"
    )
    assert _extract_tally_line_qty(text) == {"40149030": 7868.0}
    assert _extract_tally_line_uqc(text) == {"40149030": "PCS"}


def test_apply_tally_qty_sets_quantity_and_real_uqc():
    """The extracted per-HSN quantity AND unit are applied onto the HSN-summary
    line items, so a "pcs" invoice reports PCS rather than a hardcoded default."""
    items = [PhoenixLineItem(hsn_sc="40149030", txval=133122.0, rt=5)]
    _apply_tally_qty(items, {"40149030": 7868.0}, {"40149030": "PCS"})
    assert items[0].qty == 7868.0
    assert items[0].uqc == "PCS"


def test_apply_tally_qty_splits_total_across_rows_sharing_one_hsn():
    """Tally can split one HSN+rate into two summary rows (seen on MSRM inv 0040:
    92,100 + 100,100 of HSN 39233090 @18%). The single goods-line total quantity
    must be split by taxable share, not assigned in full to each row, or the
    aggregated HSN summary double-counts it (23,400 instead of the real 11,700)."""
    items = [
        PhoenixLineItem(hsn_sc="39233090", txval=92100.0, rt=18),
        PhoenixLineItem(hsn_sc="39233090", txval=100100.0, rt=18),
    ]
    _apply_tally_qty(items, {"39233090": 11700.0}, {"39233090": "PCS"})
    assert round(items[0].qty + items[1].qty, 2) == 11700.0
    assert all(item.uqc == "PCS" for item in items)


def test_extract_tally_hsn_summary_trusts_tax_amount_over_mislabeled_rate():
    """A source invoice can have a genuine data-entry error: the rate LABEL in
    the HSN summary table says one thing (e.g. 18%) while the tax AMOUNT right
    next to it reflects a different, correct rate (e.g. 5% of the taxable
    value). The amount actually charged is money, not a label typo, so the
    effective rate must be derived from it instead of trusted blindly."""
    text = "39269099 129600.00 18% 6480.00 6480.00\n"
    items = _extract_tally_hsn_summary(text, "36", "33")
    assert len(items) == 1
    assert items[0].rt == 5
    assert items[0].txval == 129600.00
    assert items[0].iamt == 6480.00


def test_extract_tally_hsn_summary_doubles_component_rate_for_intra_state():
    """On an intra-state invoice the HSN summary lists CGST and SGST separately
    and this pattern captures only the CGST half. The derived percentage must be
    doubled to recover the full GST rate (2.5% CGST → 5% GST, 9% CGST → 18%),
    otherwise it snaps to the wrong slab and the invoice fails to reconcile."""
    # 2.5% CGST + 2.5% SGST = 5% GST (supplier and buyer both state 36).
    items = _extract_tally_hsn_summary("39269099 58926.00 2.50% 1473.15 2.50% 1473.15 2946.30\n", "36", "36")
    assert len(items) == 1
    assert items[0].rt == 5
    assert items[0].camt == 1473.15
    assert items[0].samt == 1473.15
    assert items[0].iamt == 0

    # 9% CGST + 9% SGST = 18% GST.
    items = _extract_tally_hsn_summary("40149030 38250.00 9% 3442.50 9% 3442.50 6885.00\n", "36", "36")
    assert len(items) == 1
    assert items[0].rt == 18


def test_extract_tally_hsn_summary_captures_malformed_hsn_length():
    """A mistyped 9-digit HSN on the source invoice must still be captured as
    a line item (so the existing HSN-format validator can flag it) rather than
    silently vanishing because the code only looked for exactly 8 digits."""
    text = "392330090 100100.00 18% 18018.00 18018.00\n"
    items = _extract_tally_hsn_summary(text, "36", "37")
    assert len(items) == 1
    assert items[0].hsn_sc == "392330090"
    assert items[0].txval == 100100.00


def test_find_all_distinct_gst_rates():
    text = "IGST @5% 5 % 6,314.50\nOutput IGST@18% 18 % 1,30,540.00\n"
    assert _find_all_distinct_gst_rates(text) == {5.0, 18.0}


def test_extract_rate_tax_totals_igst_and_cgst_sgst():
    igst = _extract_rate_tax_totals("IGST @5% 5 % 6,314.50\nOutput IGST@18% 18 % 1,30,540.00\n")
    assert igst == {5.0: 6314.50, 18.0: 130540.00}
    # CGST + SGST component lines fold to the full rate and sum.
    intra = _extract_rate_tax_totals("Output CGST@9% 9 % 3,442.50\nOutput SGST@9% 9 % 3,442.50\n")
    assert intra == {18.0: 6885.00}


def test_extract_hsn_taxable_breakdown_keeps_duplicate_hsn():
    text = (
        "HSN/SAC Taxable\nValue\n"
        "70109000 2,86,191.50\n"
        "40149030 47,700.00\n"
        "40149030 24,250.00\n"
        "Total 8,51,511.00\n"
    )
    rows = _extract_hsn_taxable_breakdown(text)
    assert rows == [("70109000", 286191.50), ("40149030", 47700.00), ("40149030", 24250.00)]


def test_reconstruct_mixed_rate_unique_assignment():
    """Per-HSN rates recovered from the invoice's own per-rate tax totals when
    exactly one assignment reproduces them (inter-state → IGST)."""
    text = (
        "IGST @5% 5 % 6,314.50\nOutput IGST@18% 18 % 1,30,540.00\n"
        "70109000 2,86,191.50\n39269080 78,589.50\n39241090 2,10,580.00\n"
        "40149030 47,700.00\n40149090 2,04,200.00\n40149030 24,250.00\n"
    )
    items = _reconstruct_mixed_rate_line_items(text, "36", "24")
    assert items is not None
    by = {(i.hsn_sc, i.txval): i.rt for i in items}
    assert by[("39269080", 78589.50)] == 5
    assert by[("40149030", 47700.00)] == 5
    assert by[("70109000", 286191.50)] == 18
    assert by[("40149030", 24250.00)] == 18
    total = round(sum(i.txval + i.iamt + i.camt + i.samt + i.csamt for i in items), 2)
    assert abs(total - 988365.50) <= 1


def test_reconstruct_mixed_rate_returns_none_when_ambiguous():
    """Two equal-taxable rows can go to either bucket → more than one valid
    assignment → must refuse to guess."""
    text = (
        "IGST @5% 5 % 500.00\nOutput IGST@18% 18 % 1,800.00\n"
        "39269099 10,000.00\n40149030 10,000.00\n"
    )
    assert _reconstruct_mixed_rate_line_items(text, "36", "24") is None
