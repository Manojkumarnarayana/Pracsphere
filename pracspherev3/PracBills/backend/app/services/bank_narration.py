"""Reading a bank statement narration (Banking 2.0, BK2-02): the channel, who the other side is, the references, the free
text the payer typed and plain hints. Deterministic code only; no model calls.

The crucial rule: the purpose of a UPI, IMPS, NEFT or RTGS payment is never inferred from the channel or from the note the
payer typed. Without a remembered counterparty the next step is "Identify the recipient / payer", not a category. Only the
bank's own charges and interest suggest a type, with confidence medium.

`parse()` returns a dict stored on the statement line as `parsed`; `v` is the parser version and a line whose `parsed.v`
differs is read again (`services/banking.parsed_of`).
"""
from __future__ import annotations

import re
from typing import Any

VERSION = 1

CHANNELS = {
    "upi": "UPI", "imps": "IMPS", "neft": "NEFT", "rtgs": "RTGS", "internal_transfer": "Transfer within the bank",
    "card_settlement": "Card settlement", "card": "Card", "cash_deposit": "Cash deposit", "cash_withdrawal": "Cash withdrawal",
    "cheque": "Cheque", "ach": "ACH / NACH", "charges": "Bank charges", "interest": "Interest", "tax": "Tax", "refund": "Refund",
    "unknown": "Unknown",
}

IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
VPA_RE = re.compile(r"([A-Za-z0-9._-]+@[A-Za-z][A-Za-z0-9.]*)")
# what UPI apps print in the note field when the payer typed nothing: not a note and not a name
APP_NOTES = {"upi", "upipay", "upi pay", "payment fromph", "payment from ph", "payment from phonepe", "paid viasuperm",
             "paid via superm", "paid via supermoney", "sent from paytm", "sent using paytm", "pay to", "collect", "na", "nil",
             "no remarks", "payment", "paytm", "gpay", "phonepe", "upi transaction", ""}
HINTS = {  # hint: words that suggest it, matched on whole words or word starts in the note and narration
    "advance": ("advance", "adv"), "salary": ("salary", "sal", "wages"), "rent": ("rent",), "emi": ("emi", "loan emi"),
    "gst": ("gst", "igst", "cgst", "sgst"), "refund": ("refund", "rfnd"), "reversal": ("rev", "reversal", "reversed", "rtn", "return"),
    "loan": ("loan",),
}
IFSC_BANKS = {"SBIN": "State Bank of India", "HDFC": "HDFC Bank", "ICIC": "ICICI Bank", "UTIB": "Axis Bank",
              "KKBK": "Kotak Mahindra Bank", "YESB": "Yes Bank", "INDB": "IndusInd Bank", "IDFB": "IDFC First Bank",
              "CNRB": "Canara Bank", "UBIN": "Union Bank of India", "BARB": "Bank of Baroda", "PUNB": "Punjab National Bank",
              "FDRL": "Federal Bank", "IBKL": "IDBI Bank", "IDIB": "Indian Bank", "BKID": "Bank of India",
              "AUBL": "AU Small Finance Bank", "RATN": "RBL Bank", "PYTM": "Paytm Payments Bank", "AIRP": "Airtel Payments Bank"}
BANK_NAMES = {"STATE BANK": "State Bank of India", "SBI": "State Bank of India", "HDFC": "HDFC Bank", "ICICI": "ICICI Bank",
              "AXIS": "Axis Bank", "KOTAK": "Kotak Mahindra Bank", "YES BANK": "Yes Bank", "INDUSIND": "IndusInd Bank",
              "IDFC": "IDFC First Bank", "CANARA": "Canara Bank", "UNION BANK": "Union Bank of India",
              "BANK OF BARODA": "Bank of Baroda", "PUNJAB NATIONAL": "Punjab National Bank", "PNB": "Punjab National Bank",
              "FEDERAL": "Federal Bank", "IDBI": "IDBI Bank", "INDIAN BANK": "Indian Bank", "BANK OF INDIA": "Bank of India",
              "AU SMALL": "AU Small Finance Bank", "RBL": "RBL Bank", "PAYTM": "Paytm Payments Bank", "AIRTEL": "Airtel Payments Bank"}


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def _is_note(s: str) -> bool:
    return _clean(s).lower() not in APP_NOTES and not re.fullmatch(r"[0-9X]+", _clean(s) or "0")


def _bank_from(s: str) -> str:
    """The bank's name from an IFSC (or its first letters, "KKBK0") or a name the statement cut short ("State Ban")."""
    u = _clean(s).upper()
    if len(u) < 3:
        return ""
    if u[:4] in IFSC_BANKS and (len(u) == 4 or u[4:5] in ("0", "")):
        return IFSC_BANKS[u[:4]]
    for prefix, name in BANK_NAMES.items():
        if u.startswith(prefix) or (len(u) >= 4 and prefix.startswith(u)):
            return name
    return ""


def _hints(*texts: str) -> list[str]:
    words = re.findall(r"[a-z]+", " ".join(t.lower() for t in texts if t))
    out = []
    for hint, keys in HINTS.items():
        for k in keys:
            if " " in k:
                hit = k in " ".join(words)
            elif len(k) <= 3:
                hit = k in words  # short keys only as whole words ("rev", "emi", "sal")
            else:
                hit = any(w == k or w.startswith(k) or w.endswith(k) for w in words)  # "kumaradvance", "advances"
            if hit:
                out.append(hint)
                break
    return out


def norm_identifier(kind: str, value: str) -> str:
    """The form an identifier is remembered under: VPAs lower case, names upper case with single spaces, accounts digits."""
    v = _clean(value)
    if kind == "vpa":
        return v.lower()
    if kind == "name":
        return re.sub(r"[^A-Z0-9 ]", "", v.upper()).strip()
    return re.sub(r"[^A-Z0-9]", "", v.upper())


def vpa_masked(vpa: str) -> bool:
    return vpa.upper().startswith("XX")


def vpa_matches(seen: str, full: str) -> bool:
    """Does a VPA on a statement (possibly masked and cut short by the bank, "XX4209@kotakba") belong to a full VPA
    ("ravi4209@kotakbank")?"""
    if not seen or not full or "@" not in seen or "@" not in full:
        return False
    s_local, s_handle = seen.lower().split("@", 1)
    f_local, f_handle = full.lower().split("@", 1)
    if not f_handle.startswith(s_handle) and not s_handle.startswith(f_handle):
        return False
    if vpa_masked(seen):
        tail = s_local[2:]
        return bool(tail) and f_local.endswith(tail)
    return s_local == f_local


def _base(channel: str = "unknown", confidence: str = "low") -> dict[str, Any]:
    return {"v": VERSION, "channel": channel, "counterparty": "", "vpa": "", "vpa_masked": False, "ifsc": "", "bank": "",
            "account_tail": "", "utr": "", "note": "", "hints": [], "type_suggestion": "", "next_step": "",
            "confidence": confidence, "reasons": [], "identifier": None, "format": ""}


def _upi(p: dict[str, Any], *, rrn: str = "", note: str = "", vpa: str = "", bank: str = "", name: str = "", fmt: str) -> None:
    p.update(channel="upi", confidence="high", format=fmt, utr=rrn, vpa=_clean(vpa), vpa_masked=vpa_masked(vpa or ""),
             bank=_bank_from(bank) or _clean(bank)[:40], counterparty=_clean(name))
    if note and _is_note(note):
        p["note"] = _clean(note)


def _named_transfer(p: dict[str, Any], channel: str, *, utr: str = "", note: str = "", name: str = "", ifsc_or_bank: str = "",
                    account: str = "", fmt: str) -> None:
    p.update(channel=channel, confidence="high", format=fmt, utr=_clean(utr), counterparty=_clean(name))
    m = IFSC_RE.search((ifsc_or_bank or "").upper())
    if m:
        p["ifsc"] = m.group(1)
        p["bank"] = _bank_from(m.group(1)[:4])
    elif ifsc_or_bank:
        p["bank"] = _bank_from(ifsc_or_bank) or _clean(ifsc_or_bank)[:40]
    if account:
        digits = re.sub(r"\D", "", account)
        if len(digits) >= 3:
            p["account_tail"] = digits[-4:]
    if note and _is_note(note) and _clean(note).upper() != _clean(name).upper():
        p["note"] = _clean(note)


def _read(desc: str, p: dict[str, Any]) -> None:  # noqa: C901, PLR0911, PLR0912 - one branch per bank format
    d = _clean(desc)
    u = d.upper()
    parts = [x.strip() for x in d.split("/")]

    # ---- ICICI
    if u.startswith("UPI/") and len(parts) >= 4 and re.fullmatch(r"\d{9,14}", parts[1] or ""):
        # UPI/<rrn>/<note>/<vpa>/<bank>/<ref>
        _upi(p, rrn=parts[1], note=parts[2], vpa=parts[3] if "@" in parts[3] else "", bank=parts[4] if len(parts) > 4 else "",
             fmt="ICICI UPI")
        return
    if u.startswith("MMT/IMPS/") and len(parts) >= 5:
        # MMT/IMPS/<rrn>/<note>/<name>/<ifsc|bank>
        _named_transfer(p, "imps", utr=parts[2], note=parts[3], name=parts[4], ifsc_or_bank=parts[5] if len(parts) > 5 else "",
                        fmt="ICICI IMPS")
        return
    if u.startswith(("INF/INFT/", "INF/NEFT/", "INF/RTGS/")) and len(parts) >= 4:
        # INF/INFT/<id>/<note>/<name>: ICICI internet banking transfer (INFT within ICICI)
        ch = {"INFT": "internal_transfer", "NEFT": "neft", "RTGS": "rtgs"}[parts[1].upper()]
        _named_transfer(p, ch, utr=parts[2], note=parts[3], name=parts[4] if len(parts) > 4 else "", fmt=f"ICICI {parts[1].upper()}")
        return
    if u.startswith(("EZY/ICICIPOS_SET", "POS SETTLEMENT", "MERCHANT SETTL", "EDC SETTL")) or re.match(r"^[A-Z]{2,5}/\w*POS_?SET", u):
        p.update(channel="card_settlement", confidence="high", format="Card settlement")
        m = re.search(r"SET_([0-9X]+)_(\d{6})", u)
        if m:
            p["reasons"].append(f"Card machine (MID ...{m.group(1)[-4:]}) settlement of sales on "
                                f"{m.group(2)[:2]}-{m.group(2)[2:4]}-20{m.group(2)[4:]}")
        return

    # ---- HDFC
    if u.startswith("UPI-") and d.count("-") >= 3:
        # UPI-<NAME>-<vpa>-<IFSC>-<rrn>-<note>
        bits = d.split("-")
        vpa = next((x for x in bits if "@" in x), "")
        rrn = next((x for x in bits if re.fullmatch(r"\d{9,14}", x)), "")
        ifsc = next((x for x in bits if IFSC_RE.fullmatch(x.upper() or "")), "")
        note = bits[-1] if bits[-1] not in (rrn, vpa, ifsc) else ""
        _upi(p, rrn=rrn, note=note, vpa=vpa, bank=ifsc[:4], name=bits[1], fmt="HDFC UPI")
        if ifsc:
            p["ifsc"] = ifsc.upper()
        return
    if u.startswith("IMPS-") and d.count("-") >= 2:
        # IMPS-<rrn>-<NAME>-<BANK>-XXXXXXXX1234-<note>
        bits = d.split("-")
        acct = next((x for x in bits if re.fullmatch(r"X*\d{3,}", x.upper()) and x.upper().startswith("X")), "")
        note = bits[5] if len(bits) > 5 else ""
        _named_transfer(p, "imps", utr=bits[1], name=bits[2], ifsc_or_bank=bits[3] if len(bits) > 3 else "", account=acct,
                        note=note, fmt="HDFC IMPS")
        return
    m = re.match(r"^(NEFT|RTGS)\s*(CR|DR)?[-/ ]+(.*)$", u)
    if m:
        rest = d[len(d) - len(m.group(3)):]
        bits = [x.strip() for x in re.split(r"[-/*]", rest) if x.strip()]
        ch = m.group(1).lower()
        ifsc = next((x for x in bits if IFSC_RE.fullmatch(x.upper())), "")
        utr = next((x for x in bits if re.fullmatch(r"[A-Z]{4}[A-Z0-9]?\d{8,}|[A-Z0-9]{12,22}", x.upper()) and x != ifsc
                    and re.search(r"\d{6}", x)), "")
        names = [x for x in bits if x not in (ifsc, utr) and re.search(r"[A-Za-z]{3}", x)]
        _named_transfer(p, ch, utr=utr, name=names[0] if names else "", note=names[1] if len(names) > 1 else "",
                        ifsc_or_bank=ifsc, fmt=f"{m.group(1)}")
        return

    # ---- SBI: "TO TRANSFER-UPI/DR/<rrn>/<NAME>/<BANK>/<vpa>/<note>", "BY TRANSFER-NEFT*<IFSC>*<UTR>*<NAME>"
    m = re.match(r"^(BY|TO) TRANSFER[- ]+(.*)$", u)
    if m:
        rest = d[len(d) - len(m.group(2)):]
        if rest.upper().startswith("UPI/"):
            b = [x.strip() for x in rest.split("/")]
            _upi(p, rrn=b[2] if len(b) > 2 else "", name=b[3] if len(b) > 3 else "", bank=b[4] if len(b) > 4 else "",
                 vpa=b[5] if len(b) > 5 and "@" in b[5] else "", note=b[6] if len(b) > 6 else "", fmt="SBI UPI")
            return
        if rest.upper().startswith(("NEFT", "RTGS", "IMPS")):
            b = [x.strip() for x in re.split(r"[*/]", rest) if x.strip()]
            ch = b[0][:4].lower()
            ifsc = next((x for x in b if IFSC_RE.fullmatch(x.upper())), "")
            names = [x for x in b[1:] if x != ifsc and re.search(r"[A-Za-z]{3}", x) and not re.search(r"\d{5}", x)]
            utr = next((x for x in b[1:] if x != ifsc and re.search(r"\d{6}", x)), "")
            _named_transfer(p, ch, utr=utr, name=names[0] if names else "", ifsc_or_bank=ifsc, fmt=f"SBI {ch.upper()}")
            return
        p.update(channel="internal_transfer", confidence="medium", format="SBI transfer")
        return

    # ---- Axis: "UPI/P2A/<rrn>/<NAME>/<BANK>/<note>", "UPI/P2M/<rrn>/<MERCHANT>/<note>"; Kotak: "UPI/<NAME>/<rrn>/<note>"
    if u.startswith("UPI/") and len(parts) >= 4:
        if parts[1].upper() in ("P2A", "P2M", "P2P", "CR", "DR") and re.fullmatch(r"\d{9,14}", parts[2]):
            _upi(p, rrn=parts[2], name=parts[3], bank=parts[4] if len(parts) > 4 else "",
                 note=parts[5] if len(parts) > 5 else "", vpa=next((x for x in parts if "@" in x), ""), fmt="Axis UPI")
            return
        if re.fullmatch(r"\d{9,14}", parts[2]):
            _upi(p, rrn=parts[2], name=parts[1], note=parts[3], vpa=next((x for x in parts if "@" in x), ""), fmt="Kotak UPI")
            return
        _upi(p, vpa=next((x for x in parts if "@" in x), ""), fmt="UPI")
        p["confidence"] = "medium"
        return
    if u.startswith(("NEFT/", "RTGS/", "IMPS/", "IMPS-", "NEFT ", "RTGS ", "IMPS ")):
        b = [x.strip() for x in re.split(r"[/ -]", d, maxsplit=3) if x.strip()]
        ch = b[0][:4].lower()
        b = [b[0]] + [x for x in b[1:] if x.upper() not in ("CR", "DR")]
        if len(b) > 1 and not re.search(r"\d", b[1]):  # no reference printed: "IMPS CR OWNER NAME"
            b = [b[0], ""] + [" ".join(b[1:])]
        _named_transfer(p, ch, utr=b[1] if len(b) > 1 else "", name=b[2] if len(b) > 2 else "",
                        ifsc_or_bank=b[3] if len(b) > 3 else "", fmt=ch.upper())
        return

    # ---- bank charges, interest, tax (the bank's own entries)
    if re.search(r"CASHDEPCHG|CHGS?\b|CHRGS?\b|CHARGES?\b|SMS ALERT|SMSCHG|\bAMC\b|DEBIT CARD FEE|MIN BAL|NON MAINT|"
                 r"\bFEE\b|STOP PMT|CHQ BOOK|SERVICE CHARGE|PENAL", u.replace(" ", " ")):
        p.update(channel="charges", confidence="high", format="Bank charges")
        if "GST" in u:
            p["reasons"].append("Includes GST: claim the input tax credit only with the bank's tax invoice for these charges")
        return
    if re.search(r"\bINT\.?\s?PD\b|INT\.PD|\bINTEREST\b|\bINT CR\b|\bINT\.COLL|\bINT COLL|CREDIT INTEREST|SB INT|INT PAID", u):
        p.update(channel="interest", confidence="high", format="Interest")
        return
    if re.search(r"\bTDS\b|\bGST\b.*\b(PAYMENT|CHALLAN)\b|\bCBDT\b|\bTAX PAYMENT\b|\bCHALLAN\b", u):
        p.update(channel="tax", confidence="medium", format="Tax")
        return

    # ---- cash, cheques, cards, mandates
    if re.search(r"\bATM\b|CASH WDL|CASH WITHDRAWAL|\bATW-|\bNWD-|\bEAW-|SELF CHQ|CASH PAID", u):
        p.update(channel="cash_withdrawal", confidence="high", format="Cash withdrawal")
        return
    if re.search(r"\bBY CASH\b|CASH DEP|CSH DEP|CASH DEPOSIT|\bCDM\b|BNA", u):
        p.update(channel="cash_deposit", confidence="high", format="Cash deposit")
        return
    m = re.search(r"\b(?:CLG|CHQ|CHEQUE|CHQ DEP|CHQ PAID|INWARD CLG|OUTWARD CLG)\b[^0-9]*(\d{6})?", u)
    if m:
        p.update(channel="cheque", confidence="high", format="Cheque")
        if m.group(1):
            p["utr"] = m.group(1)
            p["reasons"].append(f"Cheque number {m.group(1)}")
        return
    if re.search(r"\bN?ACH\b|\bNACH\b|ECS", u):
        p.update(channel="ach", confidence="high", format="ACH / NACH")
        bits = [x.strip() for x in re.split(r"[/-]", d) if x.strip()]
        names = [x for x in bits[1:] if re.search(r"[A-Za-z]{3}", x)
                 and not set(x.upper().split()) <= {"ACH", "NACH", "DR", "CR", "ECS"}]
        p["counterparty"] = names[0] if names else ""
        return
    if re.search(r"\bPOS\b|\bPCD/|\bVPS/|\bIPS/|\bECOM\b|DEBIT CARD|CARD PURCHASE|\bVIN/|\bMPS/", u):
        p.update(channel="card", confidence="medium", format="Card")
        bits = [x.strip() for x in re.split(r"[/ ]", d) if x.strip()]
        names = [x for x in bits[1:] if re.search(r"[A-Za-z]{3}", x) and x.upper() not in ("POS", "PCD", "VPS", "IPS", "ECOM")]
        p["counterparty"] = names[0] if names else ""
        return
    if re.search(r"\bREFUND\b|\bRFND\b", u):
        p.update(channel="refund", confidence="medium", format="Refund")
        return


TRANSFERS = ("upi", "imps", "neft", "rtgs", "internal_transfer")


def _guidance(p: dict[str, Any], direction: str) -> None:
    """What to do next, in plain words, and the only type suggestions allowed (the bank's own charges and interest)."""
    out = direction == "withdrawal"
    ch = p["channel"]
    if ch in TRANSFERS:
        p["next_step"] = "Identify the recipient" if out else "Identify the payer"
        p["reasons"].append(f"A {CHANNELS[ch]} {'payment' if out else 'receipt'} says how the money moved, not what it was for")
        if p["note"]:
            p["reasons"].append(f"The note \"{p['note']}\" was typed by the payer; it is a hint, not a category")
    elif ch == "card_settlement":
        p["next_step"] = "Reconcile the card settlement with that day's card sales"
    elif ch == "charges":
        p["type_suggestion"] = "other_withdrawal" if out else "expense_refund"
        p["next_step"] = "Record bank charges" if out else "Record the charges reversed by the bank"
        p["type_confidence"] = "medium"
    elif ch == "interest":
        p["type_suggestion"] = "other_withdrawal" if out else "interest_income"
        p["next_step"] = "Record interest charged by the bank" if out else "Record interest received"
        p["type_confidence"] = "medium"
    elif ch == "tax":
        p["next_step"] = "Record the tax paid or deducted (keep the challan)"
    elif ch == "cash_withdrawal":
        p["next_step"] = "Record where the cash went (cash in hand, petty cash or drawings)"
    elif ch == "cash_deposit":
        p["next_step"] = "Identify who deposited the cash and why"
    elif ch == "cheque":
        p["next_step"] = "Match the cheque to its payment or receipt"
    elif ch == "ach":
        p["next_step"] = "Identify the mandate (EMI, insurance, SIP or a subscription)"
    elif ch == "card":
        p["next_step"] = "Identify the merchant and record the expense"
    elif ch == "refund":
        p["next_step"] = "Find the payment that was refunded"
    else:
        p["next_step"] = "Read the narration and identify the transaction"
    if "reversal" in p["hints"]:
        p["reasons"].append("Looks like a reversal: find the original line before recording anything")


def parse(description: str, reference: str = "", direction: str = "withdrawal") -> dict[str, Any]:
    """Read one narration. `direction` is "withdrawal" (money out) or "deposit" (money in)."""
    p = _base()
    _read(description or "", p)
    # a payment's hints come from the payer's note only (a name like "Parent Co" is not rent); other lines from the narration
    p["hints"] = _hints(p["note"]) if p["channel"] in TRANSFERS else _hints(description)
    if p["vpa"] and p["vpa_masked"]:
        p["reasons"].append(f"The bank masks the UPI ID ({p['vpa']}); more than one payee can share it")
    _guidance(p, direction)
    # what a person can remember this line's other side by (strongest first)
    if p["vpa"]:
        p["identifier"] = {"type": "vpa", "value": norm_identifier("vpa", p["vpa"]), "masked": p["vpa_masked"]}
    elif p["ifsc"] and p["account_tail"]:
        p["identifier"] = {"type": "ifsc_account", "value": norm_identifier("ifsc_account", f"{p['ifsc']}{p['account_tail']}"),
                           "masked": False}
    elif p["counterparty"] and len(norm_identifier("name", p["counterparty"])) >= 3:
        p["identifier"] = {"type": "name", "value": norm_identifier("name", p["counterparty"]), "masked": False}
    return p
