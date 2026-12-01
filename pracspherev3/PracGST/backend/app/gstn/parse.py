"""Pure parsers for what the GST portal pages show. No browser, no database.

The portal sends JSON to its own pages, and also draws it as tables. The runner hands both to these functions:
`rows_from(json_payloads, tables, aliases)` finds the first list of records whose keys (or table headers) match the
expected columns, so a renamed JSON key or a table-only page still parses. Column names are matched loosely
(case, spaces and punctuation ignored).
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from ..gst.gstin import is_valid_gstin
from ..gst.periods import valid_period
from ..gst.states import LEGACY_STATES, STATES


def _k(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def pick(rec: dict, aliases: Iterable[str], default: Any = "") -> Any:
    norm = {_k(k): v for k, v in rec.items()}
    for a in aliases:
        v = norm.get(_k(a))
        if v not in (None, ""):
            return v
    return default


def money(v: Any) -> float:
    if v in (None, "", "-"):
        return 0.0
    s = re.sub(r"[^0-9.\-]", "", str(v))
    try:
        return float(Decimal(s)) if s not in ("", "-", ".") else 0.0
    except InvalidOperation:
        return 0.0


def _records(node: Any) -> Iterable[list[dict]]:
    """Every list of dicts inside a JSON payload, outermost first."""
    if isinstance(node, list):
        if node and all(isinstance(x, dict) for x in node):
            yield node
        for x in node:
            yield from _records(x)
    elif isinstance(node, dict):
        for v in node.values():
            yield from _records(v)


def rows_from(payloads: list[Any], tables: list[dict], needed: Iterable[str], minimum: int = 2) -> list[dict]:
    """First record list (JSON first, then visible tables) that has at least `minimum` of the `needed` column aliases."""
    want = {_k(n) for n in needed}
    for p in payloads:
        for recs in _records(p):
            keys = {_k(k) for r in recs[:5] for k in r.keys()}
            if len(want & keys) >= minimum:
                return recs
    for t in tables or []:
        keys = {_k(h) for h in t.get("headers", [])}
        if len(want & keys) >= minimum:
            return [{k: v for k, v in r.items() if k != "__cells"} for r in t.get("rows", [])]
    return []


def parse_date(v: Any) -> str | None:
    if not v:
        return None
    s = str(v).strip()
    for cand in dict.fromkeys((s, s.split(" ")[0])):
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%d %b %Y", "%d-%b-%Y"):
            try:
                return datetime.strptime(cand, fmt).date().isoformat()
            except ValueError:
                continue
    m = re.search(r"(\d{2})[/-](\d{2})[/-](\d{4})", s)
    return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat() if m else None


MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], 1)}


def to_period(v: Any, fy: str | None = None) -> str | None:
    """'October 2026', '102026', 'Oct-2026', '2026-10' -> '102026'. A month name alone needs the FY ('2025-26')."""
    if v is None:
        return None
    s = str(v).strip()
    if valid_period(s):
        return s
    m = re.fullmatch(r"(\d{4})-(\d{2})", s)
    if m:
        return f"{m.group(2)}{m.group(1)}"
    words = re.findall(r"[A-Za-z]+|\d{4}|\d{2}", s)
    month = next((MONTHS[w.lower()] for w in words if w.lower() in MONTHS), None)
    if month is None:
        month = next((MONTHS[k] for w in words for k in MONTHS if len(w) >= 3 and k.startswith(w.lower())), None)
    year = next((int(w) for w in words if len(w) == 4 and w.isdigit()), None)
    if month and not year and fy:
        start = int(fy[:4])
        year = start if month >= 4 else start + 1
    return f"{month:02d}{year}" if month and year else None


# ---------------------------------------------------------------- profile (Add Client "Get Details") -----------------
PROFILE_FIELDS = {
    "legal_name": ("Legal Name of Business", "lgnm", "legalName", "Legal Name"),
    "trade_name": ("Trade Name", "tradeNam", "tradeName", "trdnm"),
    "gstin": ("GSTIN", "GSTIN/UIN", "gstin"),
    "registration_type": ("Taxpayer Type", "dty", "Type of Taxpayer", "taxpayerType"),
    "constitution": ("Constitution of Business", "ctb", "constitution"),
    "status": ("GSTIN / UIN Status", "Status", "sts", "gstinStatus"),
    "registration_date": ("Date of Registration", "rgdt", "Effective Date of registration"),
    "email": ("Email Address", "Email", "email", "emailId"),
    "phone": ("Mobile Number", "Mobile", "mobNum", "mobile", "Phone"),
    "contact_person": ("Name of Authorized Signatory", "Primary Authorized Signatory", "authSignatory", "Contact Person"),
    "address": ("Principal Place of Business", "Address of Principal Place of Business", "adr", "pradr", "address"),
    "jurisdiction": ("Administrative Office", "State Jurisdiction", "stj", "Jurisdiction"),
    "center_jurisdiction": ("Other Office", "Centre Jurisdiction", "ctj"),
}


def _flatten(node: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, (dict, list)):
                out.update(_flatten(v, k))
            else:
                out.setdefault(k, v)
                if prefix:
                    out.setdefault(f"{prefix}.{k}", v)
    elif isinstance(node, list):
        for x in node[:1]:
            out.update(_flatten(x, prefix))
    return out


def _address_from(rec: dict) -> str:
    """Portal JSON keeps the address in parts (bno, flno, bnm, st, loc, dst, stcd, pncd)."""
    parts = [pick(rec, (k,)) for k in ("bno", "flno", "bnm", "st", "loc", "city", "dst", "stcd", "pncd")]
    return ", ".join(str(p) for p in parts if p)


def gstin_in_text(text: str) -> str:
    """The first valid GSTIN (checksum included) written on a page, or "". The signed-in pages print the GSTIN in
    the header and on the profile; used when the profile's labels and JSON did not give it."""
    for m in re.finditer(r"(?<![0-9A-Z])([0-9]{2}[A-Z0-9]{10}[0-9A-Z]{3})(?![0-9A-Z])", (text or "").upper()):
        if is_valid_gstin(m.group(1)):
            return m.group(1)
    return ""


def parse_profile(payloads: list[Any], labels: dict[str, str]) -> dict:
    flat: dict[str, Any] = {}
    for p in payloads:
        flat.update({k: v for k, v in _flatten(p).items() if k not in flat})
    src = {**labels, **{k: v for k, v in flat.items() if v not in (None, "")}}
    out = {f: str(pick(src, aliases, "")).strip() for f, aliases in PROFILE_FIELDS.items()}
    if not out["address"] or out["address"].startswith("{"):
        out["address"] = _address_from(flat)
    out["pincode"] = _pincode(out["address"]) or str(pick(flat, ("pncd",), "")) or ""
    out["city"] = str(pick(flat, ("city",), "")) or city_from_address(out["address"])
    # The address in parts as well as in one line. The portal's own parts win when its JSON carries them.
    parts = split_address(out["address"])
    out["city"] = out["city"] or parts["city"]
    del parts["city"]
    if pick(flat, ("bno",)) or pick(flat, ("st",)) or pick(flat, ("loc",)):
        own = lambda *keys: ", ".join(str(pick(flat, (k,))).strip() for k in keys if pick(flat, (k,)))  # noqa: E731
        parts.update({"address_building": own("bno", "flno", "bnm"), "address_street": own("st", "landMark", "lm"),
                      "address_locality": own("loc"), "district": own("dst") or parts["district"]})
    out.update(parts)
    # Jurisdiction stays its own field. (OPTOTAX's Add Client put "State - ..., Division - ..., Circle - ..." into City.)
    out.update(split_jurisdiction(out["jurisdiction"]))
    return out


_STATE_NAMES = {_k(n) for n in (*STATES.values(), *LEGACY_STATES.values())}


def split_address(addr: str) -> dict[str, str]:
    """The portal writes a place of business as one line: building / flat / plot no., floor, name of premises, road /
    street, landmark, locality, city, district, state, PIN, with ", " between them and nothing for an empty part (so
    an empty part shows as ",,"). The parts are counted from the end, where they are certain: PIN, state, district,
    city, locality. What is left in front is the building and the street; they are divided at the empty part when
    there is one, otherwise the last piece is taken as the street. A guess the user can correct on the screen."""
    raw = (addr or "").split(",")
    blank = lambda x: not x.strip()  # noqa: E731
    while raw and (blank(raw[-1]) or re.fullmatch(r"\d{6}", raw[-1].strip())):
        raw.pop()
    has_state = bool(raw) and _k(raw[-1]) in _STATE_NAMES
    if has_state:
        raw.pop()
    tail = {}
    for name in (("district", "city", "address_locality") if has_state else ("city", "address_locality")):
        if len([p for p in raw if not blank(p)]) > 1:  # always leave something for the building
            tail[name] = raw.pop().strip()
            while raw and blank(raw[-1]):
                raw.pop()
    gap = next((i for i in range(len(raw) - 1, -1, -1) if blank(raw[i])), None)
    if gap is not None:
        front, back = raw[:gap], raw[gap + 1:]
    elif len(raw) > 1:
        front, back = raw[:-1], raw[-1:]
    else:
        front, back = raw, []
    join = lambda xs: ",".join(x for x in xs if not blank(x)).strip()  # noqa: E731  (keeps "6,11,3,14" as written)
    return {"address_building": join(front), "address_street": join(back),
            "address_locality": tail.get("address_locality", ""), "city": tail.get("city", ""),
            "district": tail.get("district", "")}


def split_jurisdiction(text: str) -> dict[str, str]:
    """'State - Telangana,Division - Shamshabad,Circle - Kismatpur (Jurisdictional Office)' in its three parts."""
    out = {"jurisdiction_state": "", "jurisdiction_division": "", "jurisdiction_circle": ""}
    for part in re.split(r",\s*(?=(?:State|Zone|Division|Circle|Range|Ward|Commissionerate|Sector)\s*-)", text or ""):
        m = re.match(r"\s*(State|Division|Circle)\s*-\s*(.+?)\s*(?:\(.*\))?\s*$", part)
        if m:
            out[f"jurisdiction_{m.group(1).lower()}"] = m.group(2).strip()
    return out


def _pincode(addr: str) -> str:
    m = re.search(r"\b(\d{6})\b", addr or "")
    return m.group(1) if m else ""


def city_from_address(addr: str) -> str:
    """The part before the state name in 'Plot 6, Gayathri Nagar, Hyderabad, Rangareddy, Telangana, 500086' is the
    district; the one before that is usually the city."""
    parts = [p.strip() for p in (addr or "").split(",") if p.strip() and not re.fullmatch(r"\d{6}", p.strip())]
    if len(parts) >= 3:
        return parts[-3]
    return parts[-2] if len(parts) == 2 else ""


# ---------------------------------------------------------------- public Search Taxpayer result -----------------------
# Labels exactly as the portal's result page prints them (LIVE 2026-11-13), in page order.
SEARCH_LABELS = ("Legal Name of Business", "Trade Name", "Effective Date of registration", "Constitution of Business",
                 "GSTIN / UIN Status", "Taxpayer Type", "Administrative Office", "Other Office",
                 "Principal Place of Business", "Whether Aadhaar Authenticated?", "Whether e-KYC Verified?",
                 "Additional Trade Name", "Nature Of Core Business Activity", "Nature of Business Activities",
                 "Dealing In Goods and Services")
# Keys of the JSON the search page loads. Not confirmed against a captured response; they only fill what the visible
# page did not give.
SEARCH_JSON = {
    "Legal Name of Business": ("lgnm",), "Trade Name": ("tradeNam",), "Effective Date of registration": ("rgdt",),
    "Constitution of Business": ("ctb",), "GSTIN / UIN Status": ("sts",), "Taxpayer Type": ("dty",),
    "Administrative Office": ("stj",), "Other Office": ("ctj",), "Principal Place of Business": ("adr",),
    "Whether Aadhaar Authenticated?": ("adhrVFlag",), "Whether e-KYC Verified?": ("ekycVFlag",),
    "Nature Of Core Business Activity": ("ntcrbs",),
}
_NA = ("", "na", "n/a", "-", "not available")


def _label_blocks(text: str) -> tuple[str, dict[str, list[str]]]:
    """Split the result page's text into {label: [lines under it]}. Returns (gstin from the heading, blocks)."""
    known = {_k(l): l for l in SEARCH_LABELS}
    gstin, cur, started = "", None, False
    blocks: dict[str, list[str]] = {}
    for raw in (text or "").splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        if not started:
            m = re.match(r"Search Result based on GSTIN\s*/?\s*UIN\s*:?\s*([0-9A-Z]{15})?", line, re.I)
            if m:
                started, gstin = True, (m.group(1) or "")
            continue
        if line.upper().startswith("HSN:") or line.upper().startswith("SHOW FILING"):
            break
        label = known.get(_k(line))
        if label:
            cur = label
            blocks.setdefault(cur, [])
        elif cur:
            blocks[cur].append(line)
    return gstin, blocks


def _office(lines: list[str]) -> str:
    """'(JURISDICTION - STATE)', 'State - Telangana', 'Division - X' -> 'State - Telangana, Division - X'."""
    parts: list[str] = []
    for l in lines:
        if re.fullmatch(r"\(?\s*JURISDICTION\s*-\s*\w+\s*\)?", l, re.I):
            continue
        parts += [x.strip() for x in re.split(r",(?=\s*[A-Za-z ]+ - )", l) if x.strip()]
    return ", ".join(parts)


def _yes_no(v: str) -> str:
    s = str(v).strip()
    return {"y": "Yes", "n": "No", "true": "Yes", "false": "No"}.get(s.lower(), s)


def parse_search(payloads: list[Any], text: str, tables: list[dict]) -> dict:
    """The public Search Taxpayer result: everything the page shows. Visible page first, the page's own JSON second."""
    gstin, blocks = _label_blocks(text)
    flat: dict[str, Any] = {}
    for p in payloads:
        flat.update({k: v for k, v in _flatten(p).items() if k not in flat})

    def val(label: str, joiner: str = " ") -> str:
        v = joiner.join(blocks.get(label, [])).strip()
        if v.lower() in _NA:
            j = pick(flat, SEARCH_JSON.get(label, ()), "")
            v = "" if isinstance(j, (dict, list)) else str(j).strip()
        return "" if v.lower() in _NA else v

    taxpayer_type = val("Taxpayer Type")
    aadhaar_lines = blocks.get("Whether Aadhaar Authenticated?", [])
    aadhaar = _yes_no(aadhaar_lines[0]) if aadhaar_lines else _yes_no(val("Whether Aadhaar Authenticated?"))
    aadhaar_on = parse_date(" ".join(aadhaar_lines[1:])) or parse_date(pick(flat, ("adhrVdt",), ""))
    address = val("Principal Place of Business")
    state_office = _office(blocks.get("Administrative Office", [])) or str(pick(flat, ("stj",), ""))
    center_office = _office(blocks.get("Other Office", [])) or str(pick(flat, ("ctj",), ""))
    activities = [re.sub(r"^\d+\.\s*", "", l) for l in blocks.get("Nature of Business Activities", [])]
    if not activities and isinstance(_find(payloads, "nba"), list):
        activities = [str(x) for x in _find(payloads, "nba")]

    goods: list[dict] = []
    services: list[dict] = []
    for t in tables or []:
        heads = {_k(h) for h in t.get("headers", [])}
        if not ({"goods", "services", "hsn"} & heads):
            continue
        for r in t.get("rows", []):
            c = list(r.get("__cells") or []) + ["", "", "", ""]
            if _k(c[0]) == "hsn" or _k(c[1]) == "description":
                continue
            if c[0] or c[1]:
                goods.append({"hsn": c[0], "description": c[1]})
            if c[2] or c[3]:
                services.append({"sac": c[2], "description": c[3]})
    if not goods:
        goods = [{"hsn": str(pick(g, ("hsncd",))), "description": str(pick(g, ("gdes",)))} for g in (_find(payloads, "bzgddtls") or [])
                 if isinstance(g, dict)]
    if not services:
        services = [{"sac": str(pick(g, ("saccd",))), "description": str(pick(g, ("sdes",)))} for g in (_find(payloads, "bzsdtls") or [])
                    if isinstance(g, dict)]

    gstin = (gstin or str(pick(flat, ("gstin",), ""))).upper()
    parts = split_address(address)  # the same parts the signed-in profile gives (Add client fills from either)
    city = parts.pop("city") or city_from_address(address)
    return {
        **parts, **split_jurisdiction(state_office),
        "gstin": gstin, "state_code": gstin[:2], "legal_name": val("Legal Name of Business"), "trade_name": val("Trade Name"),
        "registration_date": parse_date(val("Effective Date of registration")) or "",
        "constitution": val("Constitution of Business"), "status": val("GSTIN / UIN Status"),
        "taxpayer_type": taxpayer_type, "registration_type": "composition" if "composition" in taxpayer_type.lower() else "regular",
        "jurisdiction": state_office, "center_jurisdiction": center_office,
        "address": address, "city": city, "pincode": _pincode(address),
        "aadhaar_authenticated": aadhaar, "aadhaar_authenticated_on": aadhaar_on or "",
        "ekyc_verified": _yes_no(val("Whether e-KYC Verified?")),
        "core_activity": val("Nature Of Core Business Activity"), "business_activities": activities,
        "goods": goods, "services": services,
    }


def _find(node: Any, key: str) -> Any:
    """First value stored under `key` anywhere in the payloads."""
    if isinstance(node, dict):
        for k, v in node.items():
            if _k(k) == _k(key):
                return v
        for v in node.values():
            got = _find(v, key)
            if got is not None:
                return got
    elif isinstance(node, list):
        for x in node:
            got = _find(x, key)
            if got is not None:
                return got
    return None


# ---------------------------------------------------------------- ledgers ---------------------------------------------
HEADS = ("igst", "cgst", "sgst", "cess")
MINOR = ("tax", "interest", "penalty", "fee", "others")


def parse_cash_ledger(payloads: list[Any], tables: list[dict]) -> dict:
    """Cash ledger balance per major head (IGST/CGST/SGST/CESS) and minor head (tax, interest, penalty, fee, others)."""
    out = {h: {m: 0.0 for m in MINOR} for h in HEADS}
    for p in payloads:
        for h in HEADS:
            node = _find_key(p, h)
            if isinstance(node, dict):
                for m in MINOR:
                    out[h][m] = money(pick(node, (m, {"tax": "tx", "interest": "intr", "penalty": "pen", "fee": "fee",
                                                      "others": "oth"}[m], f"{m}s")))
    if not any(v for h in out.values() for v in h.values()):
        for t in tables or []:
            for r in t.get("rows", []):
                head = _k(r.get("__cells", [""])[0])
                if head in HEADS:
                    for m in MINOR:
                        out[head][m] = money(pick(r, (m, {"fee": "Late Fee", "others": "Others"}.get(m, m))))
    for h in HEADS:
        out[h]["total"] = round(sum(out[h][m] for m in MINOR), 2)
    out["total"] = round(sum(out[h]["total"] for h in HEADS), 2)
    return out


def parse_credit_ledger(payloads: list[Any], tables: list[dict]) -> dict:
    out = {h: 0.0 for h in HEADS}
    for p in payloads:
        for h, alias in (("igst", "igst"), ("cgst", "cgst"), ("sgst", "sgst"), ("cess", "cess")):
            v = _find_key(p, f"{alias}_bal") or _find_key(p, alias)
            if isinstance(v, (int, float, str)) and str(v).strip():
                out[h] = money(v)
    if not any(out.values()):
        rows = rows_from([], tables, ("IGST", "CGST", "SGST", "CESS", "Description"), minimum=3)
        for r in rows:
            if "balance" in _k(pick(r, ("Description", "Particulars"), "")) or len(rows) == 1:
                for h in HEADS:
                    out[h] = money(pick(r, (h.upper(), f"Integrated Tax" if h == "igst" else h)))
    out["total"] = round(sum(out[h] for h in HEADS), 2)
    return out


def _find_key(node: Any, key: str) -> Any:
    if isinstance(node, dict):
        for k, v in node.items():
            if _k(k) == _k(key):
                return v
        for v in node.values():
            got = _find_key(v, key)
            if got is not None:
                return got
    elif isinstance(node, list):
        for x in node:
            got = _find_key(x, key)
            if got is not None:
                return got
    return None


# ---------------------------------------------------------------- challans --------------------------------------------
CHALLAN_COLS = {
    "cpin": ("CPIN", "cpin"),
    "created_on": ("Created On", "Challan Created Date", "crtDt", "createdOn", "challan_dt"),
    "amount": ("Amount", "Total Amount", "Challan Amount", "totAmt", "amount"),
    "mode": ("Mode", "Payment Mode", "pymtMode", "mode"),
    "status": ("Challan Status", "Status", "sts", "status"),
    "cin": ("CIN", "cin"),
    "bank": ("Bank", "Bank Name", "bnkNm"),
    "brn": ("BRN", "Bank Reference Number", "brn"),
    "deposited_on": ("Date of Deposit", "Deposit Date", "pymtDt", "CIN Date"),
    "reason": ("Reason For Challan", "Reason", "rsn"),
}


def parse_challans(payloads: list[Any], tables: list[dict]) -> list[dict]:
    rows = rows_from(payloads, tables, ("CPIN", "Created On", "Amount", "Challan Status", "Mode", "cpin", "totAmt"))
    out = []
    for r in rows:
        c = {f: pick(r, a, "") for f, a in CHALLAN_COLS.items()}
        if not c["cpin"]:
            continue
        c["amount"] = money(c["amount"])
        c["created_on"] = parse_date(c["created_on"]) or c["created_on"] or None
        c["deposited_on"] = parse_date(c["deposited_on"]) or None
        st = str(c["status"]).lower()
        c["paid"] = "paid" in st and "not" not in st or bool(c["cin"])
        out.append(c)
    return out


# ---------------------------------------------------------------- return filing status --------------------------------
RETURN_COLS = {
    "return_type": ("Return Type", "rtntype", "returnType", "Form Type", "rtn_typ"),
    "period": ("Return Period", "Tax Period", "rtnprd", "retPrd", "period"),
    "filed_on": ("Date of Filing", "Filing Date", "dof", "filingDate"),
    "status": ("Status", "status", "Filing Status"),
    "arn": ("ARN", "arn", "ARN Number"),
    "mode": ("Mode of Filing", "mof", "Mode"),
    "valid": ("Valid", "valid", "Is Valid"),
}


def norm_return_type(v: Any) -> str:
    s = re.sub(r"\s+", "", str(v)).upper().replace("GSTR", "GSTR-").replace("--", "-")
    return s.replace("GSTR-1/IFF", "GSTR-1").replace("GSTR-IFF", "IFF")


def parse_return_status(payloads: list[Any], tables: list[dict], fy: str | None = None) -> list[dict]:
    rows = rows_from(payloads, tables, ("Return Type", "Return Period", "Date of Filing", "Status", "ARN", "rtntype", "arn"))
    out = []
    for r in rows:
        c = {f: pick(r, a, "") for f, a in RETURN_COLS.items()}
        if not c["return_type"]:
            continue
        c["return_type"] = norm_return_type(c["return_type"])
        c["period"] = to_period(c["period"], fy) or str(c["period"])
        c["filed_on"] = parse_date(c["filed_on"])
        c["filed"] = str(c["status"]).strip().lower() in ("filed", "frozen", "submitted & filed") or bool(c["arn"]) and bool(c["filed_on"])
        out.append(c)
    return out


# ---------------------------------------------------------------- QRMP preference -------------------------------------
def parse_qrmp(payloads: list[Any], tables: list[dict]) -> list[dict]:
    rows = rows_from(payloads, tables, ("Quarter", "Preference", "Return Preference", "Selected Frequency", "qtr", "pref"))
    out = []
    for r in rows:
        q = str(pick(r, ("Quarter", "qtr", "quarter"), "")).strip()
        pref = str(pick(r, ("Return Preference", "Preference", "Selected Frequency", "pref", "preference"), "")).strip()
        if not q:
            continue
        p = pref.lower()
        out.append({"quarter": q, "preference": "quarterly" if "quarter" in p or p in ("q",) else "monthly" if p else "",
                    "window": str(pick(r, ("Selection Available From/To", "Window", "Date Range"), "")).strip()})
    return out


_FORM_RE = re.compile(r"\b([A-Z]{3})[\s-]*(\d{2}[A-Z]?)\b")


def parse_certificate_row(headers: list[str], cells: list[str]) -> dict | None:
    """One row of the portal's View / Download Certificates table -> {form, description, issued_on}.
    Columns are matched by name, loosely; without headers the order Form No., Description, Date is assumed."""
    cells = [" ".join((c or "").split()) for c in cells]
    if not any(cells):
        return None
    heads = [_k(h) for h in headers]

    def col(*words: str, default: int | None = None) -> str:
        for i, h in enumerate(heads):
            if i < len(cells) and any(w in h for w in words):
                return cells[i]
        return cells[default] if default is not None and default < len(cells) else ""

    form_cell = col("formno", "formnumber", "form", default=0)
    desc = col("description", "desc", "certificate", default=1)
    if desc == form_cell:
        desc = cells[1] if len(cells) > 1 and cells[1] != form_cell else ""
    m = _FORM_RE.search(form_cell.upper()) or _FORM_RE.search(desc.upper())
    form = f"{m.group(1)}-{m.group(2)}" if m else form_cell[:20]
    if not form:
        return None
    issued = parse_date(col("date", "issue", default=2))
    return {"form": form, "description": desc[:300], "issued_on": issued}


# ---------------------------------------------------------------- filing table (Search Taxpayer > Show Filing Table)
_RETURN_NAMES = {"GSTR3B": "GSTR-3B", "GSTR1": "GSTR-1", "GSTR1/IFF": "GSTR-1", "IFF": "GSTR-1", "CMP08": "CMP-08",
                 "GSTR4": "GSTR-4", "GSTR4X": "GSTR-4", "GSTR4ANNUAL": "GSTR-4", "GSTR5": "GSTR-5", "GSTR5A": "GSTR-5A",
                 "GSTR6": "GSTR-6", "GSTR7": "GSTR-7", "GSTR8": "GSTR-8", "GSTR9": "GSTR-9", "GSTR9A": "GSTR-9A",
                 "GSTR9C": "GSTR-9C", "GSTR10": "GSTR-10", "GSTR11": "GSTR-11", "GSTR1A": "GSTR-1A"}
_ANNUAL = {"GSTR-9", "GSTR-9A", "GSTR-9C", "GSTR-4", "GSTR-10"}
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def return_name(v: Any) -> str:
    """The portal's return code ("GSTR3B", "GSTR-1/IFF", "GSTR-4 (Annual)") in the tracker's spelling ("GSTR-3B")."""
    k = re.sub(r"[^A-Z0-9/]", "", str(v or "").upper())
    return _RETURN_NAMES.get(k, _RETURN_NAMES.get(k.split("/")[0], str(v or "").strip()))


def fy_short(v: Any) -> str:
    """'2026-2027', '2026-27' or '2026' -> '2026-27'."""
    m = re.search(r"(20\d\d)", str(v or ""))
    if not m:
        return ""
    start = int(m.group(1))
    return f"{start}-{str(start + 1)[2:]}"


def period_of_tax_period(return_type: str, fy: str, tax_period: str) -> str:
    """The tracker's period for a row: MMYYYY of the (last) month named, or the FY for annual returns and rows with
    no month (GSTR-10 shows '-')."""
    if return_type in _ANNUAL or not fy:
        return fy
    months = [_MONTHS[w[:3]] for w in re.findall(r"[a-z]+", str(tax_period).lower()) if w[:3] in _MONTHS]
    if not months:
        return fy
    m = months[-1]  # a quarter ("Jul-Sep") is filed under its last month, as the tracker keeps it
    start = int(fy[:4])
    return f"{m:02d}{start if m >= 4 else start + 1}"


def _filing_row(rtype: Any, fy_v: Any, taxp: Any, dof: Any, status: Any, mode: Any = "", raw: Any = None) -> dict | None:
    rt, fy = return_name(rtype), fy_short(fy_v)
    if not rt or not fy:
        return None
    st = str(status or "").strip()
    filed = parse_date(str(dof or "")) if st.lower() != "not filed" else None
    tp = str(taxp or "").strip()
    return {"return_type": rt, "fy": fy, "period": period_of_tax_period(rt, fy, tp), "tax_period": "" if tp == "-" else tp,
            "filed_on": filed or None, "status": st, "mode": str(mode or "").strip(), "raw": raw}


def parse_filings(payloads: list[Any], tables: list[dict]) -> list[dict]:
    """Rows of the filing table. The page's own JSON first (filingStatus[0]); the visible tables (each with the heading
    "Filing details for <return>") when no JSON could be read."""
    rows: list[dict] = []
    for p in payloads:
        fs = p.get("filingStatus") if isinstance(p, dict) else None
        items = fs[0] if isinstance(fs, list) and fs and isinstance(fs[0], list) else fs if isinstance(fs, list) else []
        for it in items:
            if isinstance(it, dict):
                r = _filing_row(it.get("rtntype"), it.get("fy"), it.get("taxp"), it.get("dof"), it.get("status"),
                                it.get("mof") or it.get("mode"), it)
                if r:
                    rows.append(r)
    if not rows:
        for t in tables or []:
            m = re.search(r"filing details for\s+(.+)", str(t.get("heading") or ""), re.I)
            if not m:
                continue
            for c in t.get("rows") or []:
                c = list(c) + ["", "", "", ""]
                if _k(c[0]) in ("financialyear", ""):
                    continue
                r = _filing_row(m.group(1), c[0], c[1], c[2], c[3], "", {"cells": c[:4]})
                if r:
                    rows.append(r)
    seen: dict[tuple, dict] = {}
    for r in rows:
        seen[(r["return_type"], r["period"])] = r  # one row per return and period (the portal lists GSTR-1 and IFF together)
    return list(seen.values())


# ---------------------------------------------------------------- return filing frequency (Search Taxpayer)
_PREF = {"M": "Monthly", "Q": "Quarterly"}


def _pref(v: Any) -> str:
    s = str(v or "").strip()
    return _PREF.get(s.upper(), s.title() if s else "Not Applicable")


def parse_frequency(payloads: list[Any], tables: list[dict], fy: str) -> tuple[list[dict], str]:
    """Q1..Q4 of one financial year: [{fy, quarter, preference}], and the portal's message when it has none. The page's
    JSON first ({status, data: {response: [{quarter, preference: M|Q}]}}), the drawn table (FY, Quarter, Frequency, ...)
    when no JSON could be read."""
    q = {f"Q{i}": "Not Applicable" for i in range(1, 5)}
    message, got = "", False
    for p in payloads:
        if not isinstance(p, dict):
            continue
        resp = (p.get("data") or {}).get("response") if isinstance(p.get("data"), dict) else None
        if isinstance(resp, list):
            got = True
            for it in resp:
                if isinstance(it, dict) and str(it.get("quarter", "")).upper() in q:
                    q[str(it["quarter"]).upper()] = _pref(it.get("preference"))
        elif isinstance(p.get("error"), dict):
            message = str(p["error"].get("message") or p["error"].get("errorCode") or "")
            if "not registered" in message.lower():  # "The user was not registered in the quarter ... helpmodules/ ..."
                message = "not registered with GST in that year."
    if not got and not message:
        for t in tables or []:
            for c in t.get("rows") or []:
                cells = [str(x).strip() for x in c]
                pairs = [(cells[i].upper(), cells[i + 1]) for i in range(len(cells) - 1) if re.fullmatch(r"Q[1-4]", cells[i].upper())]
                for k, v in pairs:
                    got = True
                    q[k] = _pref(v)
    if not got:
        return [], message
    return [{"fy": fy, "quarter": k, "preference": v} for k, v in q.items()], message
