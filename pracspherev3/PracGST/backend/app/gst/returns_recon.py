"""Books vs filed returns, and the GSTR-9 annual comparison (gap1 P2-01). Pure: no DB, FastAPI or settings imports.

"Books" are PracGST's own registers (the GSTR-1 and GSTR-3B builders run on them). "Filed" figures are what was actually
filed on the portal, typed in (or copied from the books and corrected) per month, because PracGST makes no portal calls.
GSTR-2B ITC comes from the imported 2B rows. Every difference gets a category and an action note in plain words; the
notes name the forms and sections involved (DRC-03, DRC-01B / Rule 88C, DRC-01C / Rule 88D, s.50, s.16(4)) as guidance, not
advice. Figures depend on the unverified rate set wherever tax is computed.
"""
from __future__ import annotations

HEADS = ("igst", "cgst", "sgst", "cess")

CATEGORY_LABEL = {"matched": "Matched", "under_reported": "Under-reported", "over_reported": "Over-reported",
                  "not_entered": "Filed figures not entered"}

# check -> (title, left label, right label, note when left > right, note when right > left)
CHECKS = {
    "books_vs_gstr1": (
        "Sales tax: books vs GSTR-1 filed", "Books", "GSTR-1 filed",
        "Some sales in the books are missing from the filed GSTR-1. Add them in the next GSTR-1 (or amend), and check the "
        "tax was paid in GSTR-3B; buyers cannot see these invoices in their 2B until you report them.",
        "GSTR-1 reports more than the books. Find the invoice that is not in the books (wrong period, duplicate, or a "
        "credit note not entered) and correct the books or amend GSTR-1."),
    "books_vs_gstr3b": (
        "Output tax: books vs GSTR-3B filed", "Books", "GSTR-3B filed",
        "Tax in the books is more than tax declared in GSTR-3B: tax may be short paid. Pay the difference with DRC-03 (or in "
        "the next GSTR-3B) with interest under s.50(1) from the due date of this month.",
        "GSTR-3B declared more tax than the books. Check for an invoice missing from the books; if the tax was really paid "
        "twice, adjust it in a later GSTR-3B or claim a refund."),
    "gstr1_vs_gstr3b": (
        "Liability: GSTR-1 filed vs GSTR-3B filed", "GSTR-1 filed", "GSTR-3B filed",
        "GSTR-1 shows more tax than GSTR-3B paid. Above the notified limit the portal sends DRC-01B (Rule 88C) and blocks the "
        "next GSTR-1 until you pay the difference (DRC-03) or explain it in Part B.",
        "GSTR-3B paid more than GSTR-1 shows. Usually an invoice is missing from GSTR-1 or was reported in another month; "
        "report it so buyers get the credit."),
    "itc_3b_vs_2b": (
        "ITC: GSTR-3B claimed vs GSTR-2B available", "GSTR-3B ITC", "GSTR-2B ITC",
        "More ITC was claimed than GSTR-2B shows (Rule 36(4) / s.16(2)(aa)). Reverse the excess in the next GSTR-3B (with "
        "interest if it was used) unless the supplier reports the invoices; above the limit the portal sends DRC-01C "
        "(Rule 88D).",
        "GSTR-2B shows ITC that was not claimed. Check the purchase register for missing invoices and claim them; ITC of a "
        "year lapses after 30 November of the next year (s.16(4))."),
    "itc_books_vs_3b": (
        "ITC: books vs GSTR-3B filed", "Books", "GSTR-3B filed",
        "The books carry more ITC than GSTR-3B claimed. Claim it in a later GSTR-3B within the s.16(4) time limit if it is "
        "eligible and in GSTR-2B.",
        "GSTR-3B claimed more ITC than the books. Find the purchase missing from the books, or reverse the excess ITC."),
}


def total(d: dict | None) -> float:
    return round(sum(float((d or {}).get(h) or 0) for h in HEADS), 2)


def heads(d: dict | None) -> dict:
    return {h: round(float((d or {}).get(h) or 0), 2) for h in HEADS}


def compare(check: str, left: dict | None, right: dict | None, tol: float = 1.0, period: str = "") -> dict:
    """One comparison row. `left` / `right` are tax-head dicts (igst, cgst, sgst, cess); None = figures not entered."""
    title, l_label, r_label, note_lr, note_rl = CHECKS[check]
    row = {"check": check, "title": title, "period": period, "left_label": l_label, "right_label": r_label,
           "left": total(left) if left is not None else None, "right": total(right) if right is not None else None,
           "left_heads": heads(left) if left is not None else None, "right_heads": heads(right) if right is not None else None,
           "difference": None, "category": "not_entered", "category_label": CATEGORY_LABEL["not_entered"], "action": ""}
    if left is None or right is None:
        missing = l_label if left is None else r_label
        row["action"] = f"Enter the {missing} figures for this month to compare."
        return row
    diff = round(row["left"] - row["right"], 2)
    worst = max(abs(row["left_heads"][h] - row["right_heads"][h]) for h in HEADS)
    row["difference"] = diff
    if worst <= tol:
        row["category"], row["action"] = "matched", "No action."
    elif diff > tol or (abs(diff) <= tol and worst > tol):
        row["category"], row["action"] = "under_reported", note_lr
        if abs(diff) <= tol:
            row["action"] = ("Totals agree but the split between IGST and CGST / SGST differs: check the place of supply of "
                             "the month's invoices; tax paid under the wrong head must be paid under the right one and "
                             "refunded under the wrong one (s.77).")
    else:
        row["category"], row["action"] = "over_reported", note_rl
    row["category_label"] = {"matched": "Matched", "under_reported": f"{l_label} higher",
                             "over_reported": f"{r_label} higher"}[row["category"]]
    return row


def month_rows(period: str, books1: dict | None, books3b: dict | None, filed1: dict | None, filed3b: dict | None,
               itc_2b: dict | None, tol: float = 1.0) -> list[dict]:
    """Every check for one month. books3b / filed3b: {"tax": heads, "itc": heads}."""
    b3_tax = (books3b or {}).get("tax") if books3b is not None else None
    b3_itc = (books3b or {}).get("itc") if books3b is not None else None
    f3_tax = filed3b.get("tax") if filed3b else None
    f3_itc = filed3b.get("itc") if filed3b else None
    return [compare("books_vs_gstr1", books1, filed1, tol, period),
            compare("books_vs_gstr3b", b3_tax, f3_tax, tol, period),
            compare("gstr1_vs_gstr3b", filed1, f3_tax, tol, period),
            compare("itc_3b_vs_2b", f3_itc if f3_itc is not None else b3_itc, itc_2b, tol, period),
            compare("itc_books_vs_3b", b3_itc, f3_itc, tol, period)]


def _sum(dicts: list[dict | None]) -> dict:
    out = {h: 0.0 for h in HEADS}
    for d in dicts:
        for h in HEADS:
            out[h] = round(out[h] + float((d or {}).get(h) or 0), 2)
    return out


def gstr9(fy: str, months: list[dict], tol: float = 1.0) -> dict:
    """GSTR-9 comparison for a year. months: [{period, books1, books3b, filed1, filed3b, itc_2b}] (filed may be None).

    Table 4 (outward, auto-filled from GSTR-1 on the portal), table 6 (ITC availed in GSTR-3B), table 8 (8A ITC in GSTR-2B,
    8B ITC availed, 8D = 8A - 8B: positive means ITC in 2B was not claimed and lapses; negative means more was claimed than
    2B shows) and table 9 (tax payable vs paid through GSTR-3B), each with books / filed / difference, plus month rows and
    plain-language explanations of every difference."""
    rows = [r for m in months for r in month_rows(m["period"], m.get("books1"), m.get("books3b"), m.get("filed1"),
                                                   m.get("filed3b"), m.get("itc_2b"), tol)]
    not_entered = sorted({m["period"] for m in months if m.get("filed1") is None or m.get("filed3b") is None})
    books1 = _sum([m.get("books1") for m in months])
    filed1 = _sum([m.get("filed1") for m in months])
    b3_tax = _sum([(m.get("books3b") or {}).get("tax") for m in months])
    f3_tax = _sum([(m.get("filed3b") or {}).get("tax") for m in months])
    b3_itc = _sum([(m.get("books3b") or {}).get("itc") for m in months])
    f3_itc = _sum([(m.get("filed3b") or {}).get("itc") for m in months])
    itc_2b = _sum([m.get("itc_2b") for m in months])
    taxable_books = round(sum(float((m.get("books1") or {}).get("taxable") or 0) for m in months), 2)
    taxable_filed = round(sum(float((m.get("filed1") or {}).get("taxable") or 0) for m in months), 2)

    def tbl(title, left_label, left, right_label, right):
        return {"title": title, "left_label": left_label, "right_label": right_label, "left": left, "right": right,
                "left_total": total(left), "right_total": total(right), "difference": round(total(left) - total(right), 2)}

    d8 = {h: round(itc_2b[h] - f3_itc[h], 2) for h in HEADS}
    explanations = []
    for r in rows:
        if r["category"] in ("under_reported", "over_reported"):
            explanations.append({"period": r["period"], "check": r["check"], "title": r["title"], "difference": r["difference"],
                                 "category": r["category"], "text": r["action"]})
    if not_entered:
        explanations.insert(0, {"period": "", "check": "not_entered", "title": "Filed figures missing", "difference": None,
                                "category": "not_entered",
                                "text": f"Filed GSTR-1 / GSTR-3B figures are not entered for {len(not_entered)} month(s); the "
                                        "comparison treats them as not filed. Enter them (Books vs returns screen) first."})
    if total(d8) > tol:
        explanations.append({"period": "", "check": "table_8d", "title": "Table 8D positive", "difference": total(d8),
                             "category": "under_reported",
                             "text": "ITC shown in GSTR-2B but not claimed in GSTR-3B (8D). It lapses unless claimed by 30 "
                                     "November of the next year (s.16(4)); table 8D is reported, not claimed, in GSTR-9."})
    elif total(d8) < -tol:
        explanations.append({"period": "", "check": "table_8d", "title": "Table 8D negative", "difference": total(d8),
                             "category": "over_reported",
                             "text": "More ITC was claimed in GSTR-3B than GSTR-2B shows for the year. Expect a query; "
                                     "reverse what is not supported through DRC-03 with interest."})
    return {
        "fy": fy,
        "table4": {**tbl("4. Outward supplies on which tax is payable (from GSTR-1)", "Books", books1, "GSTR-1 filed", filed1),
                   "taxable_books": taxable_books, "taxable_filed": taxable_filed},
        "table6": tbl("6. ITC availed (GSTR-3B table 4)", "Books", b3_itc, "GSTR-3B filed", f3_itc),
        "table8": {"title": "8. Other ITC information", "8A_itc_in_2b": itc_2b, "8B_itc_availed": f3_itc, "8D_difference": d8,
                   "8A_total": total(itc_2b), "8B_total": total(f3_itc), "8D_total": total(d8)},
        "table9": tbl("9. Tax payable vs paid (GSTR-3B)", "Payable (books)", b3_tax, "Paid / declared (GSTR-3B filed)", f3_tax),
        "months": rows,
        "not_entered": not_entered,
        "explanations": explanations,
        "counts": {c: sum(1 for r in rows if r["category"] == c) for c in CATEGORY_LABEL},
        "notes": ["Books = PracGST's sales and purchase registers; 'filed' = the figures typed in from the portal. The portal's "
                  "own auto-drafted GSTR-9 may differ; use it for the final return.",
                  "Tables 10-14 (next year's amendments) and 15-16 are not computed."],
    }


# 2B reconciliation categories (gst/recon.py) explained for a fresher, with the suggested action.
# gap1 P2-12 (fresher run, D-J2-2): the 2B screen is where a fresher decides on ITC, so its notes also name the ITC time
# limit (s.16(4)), blocked credits (s.17(5)) and the 180-day payment reversal (s.16(2) second proviso, Rule 37). Guidance
# only, cited and UNVERIFIED like the rest of this module.
ITC_TIME_LIMIT_NOTE = "ITC of a year can be claimed only up to 30 November of the next year (s.16(4))."
ITC_KEEP_NOTE = ("Even when it matches, do not claim blocked credits (s.17(5)), and reverse the ITC with interest if the "
                 "supplier is not paid within 180 days of the invoice (s.16(2) second proviso, Rule 37).")
RECON_HELP = {
    "matched": ("The purchase in the books and the supplier's GSTR-1 (seen in your 2B) agree.", "No action. " + ITC_KEEP_NOTE),
    "mismatch": ("The invoice is in both, but an amount, the date or the number differs.",
                 "Compare with the supplier's invoice. If the books are wrong, correct the purchase; if the supplier "
                 "reported it wrongly, ask them to amend their GSTR-1 (mark 'Follow up with supplier'). Claim ITC only up "
                 "to what 2B shows. " + ITC_TIME_LIMIT_NOTE),
    "missing_in_2b": ("The purchase is in the books but the supplier has not reported it (not in your 2B).",
                      "ITC on it is at risk (Rule 36(4) / s.16(2)(aa)). Ask the supplier to file or correct GSTR-1 (Follow up); "
                      "defer the ITC until it appears, or accept the risk with a note. " + ITC_TIME_LIMIT_NOTE),
    "missing_in_books": ("The supplier reported an invoice to you that is not in the books.",
                         "Find the purchase bill and enter it, or, if it is not your purchase, ask the supplier to correct "
                         "the GSTIN (Follow up). Do not claim ITC on it until it is in the books. " + ITC_TIME_LIMIT_NOTE),
}
