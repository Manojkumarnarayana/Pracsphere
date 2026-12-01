"""GSTR-2B vs purchase-register reconciliation (pure) and 2B file parsers.

The 2B JSON parser accepts an approximation of the portal download structure (data.docdata.b2b / cdnr).
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .gstin import validate_gstin
from .tax import D, q2


def normalize_invoice_no(s: str) -> str:
    """Upper-case, drop separators, strip leading zeros of each digit run: 'INV/0012' -> 'INV12', 'P-9-011' -> 'P911'."""
    parts = re.split(r"[^A-Za-z0-9]+", (s or "").upper())
    return "".join(re.sub(r"(?<!\d)0+(?=\d)", "", p) for p in parts if p)


@dataclass
class Doc:
    id: int
    gstin: str
    no: str
    date: date
    kind: str  # invoice|credit_note|debit_note
    value: Decimal
    taxable: Decimal
    igst: Decimal
    cgst: Decimal
    sgst: Decimal
    cess: Decimal
    itc_flag: bool = True  # books: itc_eligible; 2B: itc_available

    @property
    def tax(self) -> Decimal:
        return self.igst + self.cgst + self.sgst

    @property
    def key(self) -> tuple:
        return (self.gstin, normalize_invoice_no(self.no), self.kind)


def _diffs(b: Doc, e: Doc, tol: Decimal, tol_days: int) -> list[dict]:
    out = []
    for label, bv, ev in (("invoice_value", b.value, e.value), ("taxable_value", b.taxable, e.taxable),
                          ("igst", b.igst, e.igst), ("cgst", b.cgst, e.cgst), ("sgst", b.sgst, e.sgst), ("cess", b.cess, e.cess)):
        if abs(bv - ev) > tol:
            out.append({"field": label, "books": float(bv), "gstr2b": float(ev), "diff": float(q2(bv - ev))})
    dd = abs((b.date - e.date).days)
    if dd > tol_days:
        out.append({"field": "invoice_date", "books": b.date.isoformat(), "gstr2b": e.date.isoformat(), "diff": dd})
    if b.itc_flag and not e.itc_flag:
        out.append({"field": "itc_available", "books": "Y", "gstr2b": "N", "diff": 0})
    if normalize_invoice_no(b.no) != normalize_invoice_no(e.no):
        out.append({"field": "invoice_no", "books": b.no, "gstr2b": e.no, "diff": 0})
    return out


def reconcile(books: list[Doc], entries: list[Doc], tol_value: Decimal = Decimal("1"), tol_days: int = 0,
              scope_book_ids: set[int] | None = None) -> list[dict]:
    """Return result dicts: {category, book_id, entry_id, differences, itc_at_risk, itc_unclaimed}.

    scope_book_ids limits which unmatched books are reported as 'missing_in_2b' (books of other periods can still
    match a 2B row but are not flagged missing).
    """
    tol_value = D(tol_value)
    results: list[dict] = []
    free_entries = list(entries)
    by_key: dict[tuple, list[Doc]] = {}
    for e in free_entries:
        by_key.setdefault(e.key, []).append(e)
    unmatched_books: list[Doc] = []
    used: set[int] = set()

    def finish(b: Doc, e: Doc, diffs: list[dict]):
        used.add(e.id)
        if not diffs:
            results.append({"category": "matched", "book_id": b.id, "entry_id": e.id, "differences": [],
                            "itc_at_risk": ZERO, "itc_unclaimed": ZERO})
            return
        at_risk = ZERO
        unclaimed = ZERO
        if b.itc_flag and b.kind != "credit_note":
            at_risk = b.tax if not e.itc_flag else max(b.tax - e.tax, ZERO)
            unclaimed = max(e.tax - b.tax, ZERO) if e.itc_flag else ZERO
        results.append({"category": "mismatch", "book_id": b.id, "entry_id": e.id, "differences": diffs,
                        "itc_at_risk": q2(at_risk), "itc_unclaimed": q2(unclaimed)})

    for b in sorted(books, key=lambda x: x.id):
        cands = [e for e in by_key.get(b.key, []) if e.id not in used]
        if cands:
            cands.sort(key=lambda e: abs((e.date - b.date).days) + float(abs(e.value - b.value)))
            e = cands[0]
            finish(b, e, _diffs(b, e, tol_value, tol_days))
        else:
            unmatched_books.append(b)

    # Pass 2: same supplier + same type, value & date agree but invoice number differs (typo / re-keying)
    still: list[Doc] = []
    for b in unmatched_books:
        cands = [e for e in entries if e.id not in used and e.gstin == b.gstin and e.kind == b.kind
                 and abs(e.value - b.value) <= tol_value and abs(e.taxable - b.taxable) <= tol_value
                 and abs((e.date - b.date).days) <= tol_days]
        if cands:
            finish(b, cands[0], _diffs(b, cands[0], tol_value, tol_days))
        else:
            still.append(b)

    for b in still:
        if scope_book_ids is not None and b.id not in scope_book_ids:
            continue
        risk = q2(b.tax) if (b.itc_flag and b.kind != "credit_note") else ZERO
        results.append({"category": "missing_in_2b", "book_id": b.id, "entry_id": None, "differences": [],
                        "itc_at_risk": risk, "itc_unclaimed": ZERO})
    for e in entries:
        if e.id not in used:
            results.append({"category": "missing_in_books", "book_id": None, "entry_id": e.id, "differences": [],
                            "itc_at_risk": ZERO, "itc_unclaimed": q2(e.tax) if e.itc_flag else ZERO})
    return results


ZERO = Decimal("0.00")


# ----------------------------------------------------------------------- parsing
class ParseError(ValueError):
    pass


def parse_date(v) -> date:
    if isinstance(v, date):
        return v if not isinstance(v, datetime) else v.date()
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ParseError(f"Unrecognised date '{v}'")


def _num(v, default="0") -> Decimal:
    if v is None or str(v).strip() == "":
        return Decimal(default)
    try:
        return Decimal(str(v).replace(",", "").strip())
    except InvalidOperation:
        raise ParseError(f"Invalid number '{v}'")


def _yn(v, default=True) -> bool:
    if v is None or str(v).strip() == "":
        return default
    return str(v).strip().upper() in ("Y", "YES", "TRUE", "1")


def _entry(gstin, name, kind, no, dt, val, tx, ig, cg, sg, ce, itc, rev) -> dict:
    g = (gstin or "").strip().upper()
    r = validate_gstin(g)
    if not r.valid:
        raise ParseError(f"Supplier GSTIN '{g}' invalid: {'; '.join(r.errors)}")
    if not str(no or "").strip():
        raise ParseError("Invoice number missing")
    ig, cg, sg, ce, tx = _num(ig), _num(cg), _num(sg), _num(ce), _num(tx)
    val = _num(val, str(tx + ig + cg + sg + ce))
    return {"supplier_gstin": g, "supplier_name": name, "doc_type": kind, "invoice_no": str(no).strip(),
            "invoice_date": parse_date(dt), "invoice_value": val, "taxable_value": tx, "igst": ig, "cgst": cg,
            "sgst": sg, "cess": ce, "itc_available": itc, "reverse_charge": rev}


def parse_2b_json(raw: bytes | str) -> tuple[list[dict], list[dict]]:
    """Returns (entries, errors). Accepts {data:{docdata:{b2b:[...],cdnr:[...]}}} or {docdata:...} or {b2b:...}."""
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as ex:
        raise ParseError(f"Not valid JSON: {ex}")
    node = doc.get("data", doc) if isinstance(doc, dict) else {}
    node = node.get("docdata", node)
    entries, errors = [], []

    def amounts(x: dict) -> tuple:
        if any(k in x for k in ("txval", "igst", "cgst", "sgst")):
            return x.get("txval"), x.get("igst"), x.get("cgst"), x.get("sgst"), x.get("cess")
        items = x.get("items") or x.get("itms") or []
        tot = [Decimal(0)] * 5
        for it in items:
            it = it.get("itm_det", it)
            for i, k in enumerate(("txval", "igst", "cgst", "sgst", "cess")):
                tot[i] += _num(it.get(k, it.get({"igst": "iamt", "cgst": "camt", "sgst": "samt", "cess": "csamt"}.get(k, k))))
        return tuple(tot)

    for sec, key, kinds in (("b2b", "inv", None), ("cdnr", "nt", "note"), ("cdn", "nt", "note")):  # cdn: GSTR-2A layout
        for sup in node.get(sec, []) or []:
            for d in sup.get(key, []) or []:
                try:
                    if kinds:
                        kind = "credit_note" if str(d.get("typ", d.get("ntty", "C"))).upper().startswith("C") else "debit_note"
                        no, dt = d.get("ntnum", d.get("nt_num")), d.get("dt", d.get("nt_dt"))
                    else:
                        kind, no, dt = "invoice", d.get("inum"), d.get("dt", d.get("idt"))
                    tx, ig, cg, sg, ce = amounts(d)
                    entries.append(_entry(sup.get("ctin"), sup.get("trdnm"), kind, no, dt, d.get("val"), tx, ig, cg, sg, ce,
                                          _yn(d.get("itcavl"), True), _yn(d.get("rev"), False)))
                except ParseError as ex:
                    errors.append({"row": f"{sec}:{sup.get('ctin')}/{d.get('inum', d.get('ntnum', '?'))}", "message": str(ex)})
    if not entries and not errors:
        raise ParseError("No b2b / cdnr documents found in the file")
    return entries, errors


CSV_FIELDS = ["supplier_gstin", "supplier_name", "doc_type", "invoice_no", "invoice_date", "invoice_value",
              "taxable_value", "igst", "cgst", "sgst", "cess", "itc_available", "reverse_charge"]


def parse_2b_csv(raw: bytes | str) -> tuple[list[dict], list[dict]]:
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    rd = csv.DictReader(io.StringIO(text))
    if not rd.fieldnames:
        raise ParseError("Empty CSV")
    cols = {c.strip().lower(): c for c in rd.fieldnames}
    for need in ("supplier_gstin", "invoice_no", "invoice_date"):
        if need not in cols:
            raise ParseError(f"Missing required column '{need}'")
    entries, errors = [], []
    for n, row in enumerate(rd, start=2):
        g = lambda k: row.get(cols.get(k, ""), None)  # noqa: E731
        try:
            kind = (g("doc_type") or "invoice").strip().lower()
            kind = {"inv": "invoice", "cn": "credit_note", "dn": "debit_note", "c": "credit_note", "d": "debit_note"}.get(kind, kind)
            if kind not in ("invoice", "credit_note", "debit_note"):
                raise ParseError(f"Unknown doc_type '{kind}'")
            entries.append(_entry(g("supplier_gstin"), g("supplier_name"), kind, g("invoice_no"), g("invoice_date"),
                                  g("invoice_value"), g("taxable_value"), g("igst"), g("cgst"), g("sgst"), g("cess"),
                                  _yn(g("itc_available"), True), _yn(g("reverse_charge"), False)))
        except ParseError as ex:
            errors.append({"row": n, "message": str(ex)})
    return entries, errors
