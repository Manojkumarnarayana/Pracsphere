"""Clause checks (gap1 P2-07, spec 02 CHK-01): required clauses per template and conflict rules, reported as
explained warnings. Nothing here blocks a draft (Rule 3: only evidence and maker-checker lock a step).

Rules:
- `clause_missing`: a required clause from `app/reference/clause_rules.json` is not found in the document text;
- `dates_out_of_order`: the expiry is before the start, or the instrument starts before it is signed;
- `notice_exceeds_term` / `lock_in_exceeds_term`: the notice period or lock-in is as long as the whole term;
- `party_name_mismatch`: a typed `<slot>_name` value differs from the PracHub party picked for that slot;
- `party_not_named`: a party on the draft is never named in the document text.
"""
from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from .register import derive_term, parse_duration
from .textdiff import plain_text

REF = Path(__file__).resolve().parents[1] / "reference" / "clause_rules.json"
_DAYS = {"days": 1, "weeks": 7, "months": 30, "years": 365}


@lru_cache
def rules() -> dict[str, Any]:
    return json.loads(REF.read_text(encoding="utf-8"))


def required_clauses(template_code: str, category_code: str) -> list[dict]:
    r = rules()
    return r["templates"].get(template_code) or r["categories"].get(category_code) or []


def _norm(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").casefold()).strip()


def _date(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def _w(code: str, title: str, explanation: str, keys: list[str] | None = None) -> dict[str, Any]:
    return {"code": code, "severity": "warning", "title": title, "explanation": explanation, "keys": keys or []}


def _duration_days(text: Any, key: str) -> int | None:
    dur = parse_duration(text, "days" if key.endswith("days") else "months" if key.endswith("months") else None)
    return dur[0] * _DAYS[dur[1]] if dur else None


def check(*, template_code: str, category_code: str, field_defs: list[dict], values: dict[str, Any],
          parties: list[dict], body_html: str, effective: date | None = None, expiry: date | None = None,
          notice_days: int | None = None) -> list[dict[str, Any]]:
    """Warnings for one draft. `parties` are dicts with slot_key and snapshot (as stored on the draft)."""
    out: list[dict[str, Any]] = []
    text = plain_text(body_html or "")
    low = text.casefold()

    for c in required_clauses(template_code, category_code):
        if not any(re.search(p, low, re.I) for p in c["any"]):
            out.append(_w("clause_missing", f"Clause missing: {c['label']}",
                          f"The document has no {c['label'].lower()} clause. {c.get('why', '')}".strip()))

    # dates and term: register fields win, the template's own fields fill the gaps
    term = derive_term(field_defs, values)
    eff = effective or term["effective_date"]
    exp = expiry or term["expiry_date"]
    notice = notice_days if notice_days is not None else term["notice_period_days"]
    if eff and exp and exp < eff:
        out.append(_w("dates_out_of_order", "Expiry is before the start date",
                      f"The instrument starts on {eff:%d-%m-%Y} but expires on {exp:%d-%m-%Y}.",
                      ["expiry_date", "effective_date"]))
    signed = _date(values.get("execution_date"))
    if signed and eff and (signed - eff).days > 31:
        out.append(_w("dates_out_of_order", "Starts long before it is signed",
                      f"The term starts on {eff:%d-%m-%Y}, more than a month before the execution date "
                      f"{signed:%d-%m-%Y}. If the document records an earlier arrangement, say so in the text.",
                      ["execution_date"]))
    if signed and exp and exp < signed:
        out.append(_w("dates_out_of_order", "Expires before it is signed",
                      f"The term ends on {exp:%d-%m-%Y}, before the execution date {signed:%d-%m-%Y}.", ["execution_date"]))
    if eff and exp:
        term_days = (exp - eff).days + 1
        if notice and notice >= term_days:
            out.append(_w("notice_exceeds_term", "Notice period is as long as the term",
                          f"The notice period ({notice} days) is not shorter than the whole term ({term_days} days), so "
                          "notice could never be served in time. Shorten the notice or check the term.",
                          [term["sources"].get("notice_period_days", "notice_period_days")]))
        lock_key = next((f["key"] for f in field_defs if "lock_in" in f["key"] and f.get("type") != "checkbox"), None)
        if lock_key and values.get(lock_key) and (values.get("has_lock_in", True) not in (False, "false", "")):
            lock = _duration_days(values.get(lock_key), lock_key)
            if lock and lock >= term_days:
                out.append(_w("lock_in_exceeds_term", "Lock-in is as long as the term",
                              f"The lock-in ({values.get(lock_key)}) covers the whole term ({term_days} days), so the "
                              "termination clause can never be used.", [lock_key]))

    # party names: typed values against the PracHub party, and every party named in the text
    for p in parties:
        name = str((p.get("snapshot") or {}).get("name") or "").strip()
        if not name:
            continue
        key = f"{p['slot_key']}_name"
        typed = values.get(key)
        if typed and _norm(typed) != _norm(name) and _norm(name) not in _norm(typed):
            out.append(_w("party_name_mismatch", f"Name differs from PracHub: {p['slot_key'].replace('_', ' ')}",
                          f"The document says \"{typed}\" but the party picked from PracHub is \"{name}\". Use the "
                          "name as it appears on the party's identity documents, or pick the right party.", [key]))
        elif _norm(name) not in _norm(text) and not typed:
            out.append(_w("party_not_named", f"{name} is not named in the document",
                          f"{name} is on the draft as {p['slot_key'].replace('_', ' ')} but the text never names them."))
    return out

