"""Stamp-duty reference and the stamp evidence lock (gap1 P2-07, decisions D-32 and D-33).

The reference (`app/reference/stamp_duty.json`) is cited, read-only guidance shown next to the stamp details form.
**Nothing here computes a duty amount** (D-08): the amount paid is what staff type from the e-stamp certificate,
franking slip or stamp paper. Every entry is unverified until a professional signs it off.

The evidence lock: a stampable instrument (deeds, agreements, bonds, POAs, declarations, certificates) is marked
executed only once its stamp details are recorded, or recorded as not applicable with a reason.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import HTTPException

REF = Path(__file__).resolve().parents[1] / "reference" / "stamp_duty.json"
MODES = {"e_stamp": "e-Stamp certificate", "franking": "Franking", "stamp_paper": "Non-judicial stamp paper",
         "not_applicable": "Not applicable"}
PAID_MODES = ("e_stamp", "franking", "stamp_paper")
STAMP_KEYS = ("stamp_state", "stamp_mode", "stamp_certificate_no", "stamp_duty_paid", "stamp_date", "stamp_paid_by",
              "stamp_not_applicable_reason", "stamp_article", "stamp_reference_version")


@lru_cache
def reference() -> dict[str, Any]:
    return json.loads(REF.read_text(encoding="utf-8"))


def states() -> list[dict[str, str]]:
    return [{"code": k, "name": v["name"]} for k, v in reference()["states"].items()]


def instrument_for(category_code: str, template_code: str) -> str | None:
    m = reference()["map"]
    return m["templates"].get(template_code) or m["categories"].get(category_code)


def evidence_required(instrument_kind: str) -> bool:
    """Letters, resolutions, receipts and wills are not locked; every other instrument needs stamp details."""
    return instrument_kind in reference()["evidence_required_kinds"]


def guidance(state: str, instrument: str | None) -> dict[str, Any]:
    ref = reference()
    st = ref["states"].get(state)
    if st is None:
        raise HTTPException(422, {"code": "unknown_state", "message": f"No stamp reference for state {state!r}",
                                  "states": [s["code"] for s in states()]})
    out: dict[str, Any] = {"state": state, "state_name": st["name"], "instrument": instrument,
                           "instrument_label": ref["instruments"].get(instrument or "", ""), "source": st["source"],
                           "e_stamp": st["e_stamp"], "disclaimer": ref["disclaimer"], "version": ref["version"],
                           "verified": False, "found": False, "article": "", "duty_text": "", "registration_text": ""}
    if instrument is None:
        out["duty_text"] = "This template has no stamp-duty reference (letters, resolutions and wills usually carry none)."
        return out
    entry = next((e for e in ref["entries"] if e["state"] == state and e["instrument"] == instrument), None)
    if entry is None:
        ne = ref["not_entered"]
        out |= {"duty_text": ne["duty_text"].format(state=st["name"]), "registration_text": ne["registration_text"]}
        return out
    out |= {"found": True, "article": entry["article"], "duty_text": entry["duty_text"],
            "registration_text": entry["registration_text"],
            "verified": bool(entry.get("verified")) and bool(ref.get("verified"))}
    return out


def clean_stamp(data: dict[str, Any]) -> dict[str, Any]:
    """Normalise the stamp fields a caller sent (the dialog, `PUT /stamp`, or `execute`'s instrument)."""
    out = {k: data[k] for k in STAMP_KEYS if k in data and data[k] not in (None, "")}
    if out.get("stamp_mode") == "none":  # older dialog value
        out["stamp_mode"] = "not_applicable"
    mode = out.get("stamp_mode")
    if mode is not None and mode not in MODES:
        raise HTTPException(422, {"code": "invalid_stamp_mode", "message": f"Stamp mode must be one of {', '.join(MODES)}",
                                  "keys": ["stamp_mode"]})
    if "stamp_duty_paid" in out:
        try:
            amt = round(float(out["stamp_duty_paid"]), 2)
        except (TypeError, ValueError):
            raise HTTPException(422, {"code": "invalid_amount", "message": "Stamp duty paid must be a number",
                                      "keys": ["stamp_duty_paid"]}) from None
        if amt < 0:
            raise HTTPException(422, {"code": "invalid_amount", "message": "Stamp duty paid cannot be negative",
                                      "keys": ["stamp_duty_paid"]})
        out["stamp_duty_paid"] = amt
    if "stamp_state" in out and out["stamp_state"] not in reference()["states"]:
        raise HTTPException(422, {"code": "unknown_state", "message": "Pick Telangana or Andhra Pradesh",
                                  "keys": ["stamp_state"]})
    return out


def missing_evidence(instrument: dict[str, Any]) -> list[str]:
    """The stamp fields still needed before execution ([] = recorded)."""
    mode = instrument.get("stamp_mode")
    if mode == "none":
        mode = "not_applicable"
    if not mode:
        return ["stamp_mode"]
    if mode == "not_applicable":
        return [] if str(instrument.get("stamp_not_applicable_reason") or "").strip() else ["stamp_not_applicable_reason"]
    need = []
    if not str(instrument.get("stamp_certificate_no") or "").strip():
        need.append("stamp_certificate_no")
    if instrument.get("stamp_duty_paid") in (None, ""):
        need.append("stamp_duty_paid")
    return need


def recorded(instrument: dict[str, Any]) -> bool:
    return not missing_evidence(instrument)


def require_evidence(instrument_kind: str, instrument: dict[str, Any]) -> None:
    """Evidence lock (Rule 3): execution of a stampable instrument needs its stamp details."""
    if not evidence_required(instrument_kind):
        return
    need = missing_evidence(instrument)
    if need:
        raise HTTPException(422, {"code": "stamp_evidence_required",
                                  "message": "Record the stamp details first (e-stamp, franking or stamp paper number and the "
                                             "amount paid), or mark stamp duty not applicable with a reason",
                                  "keys": need})
