"""Tally connector: companies, masters and vouchers as PracBridge records; approved writes posted as-is."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from ..tally import parse, requests
from ..tally.client import TallyClient


def _amount(text: str) -> Decimal:
    try:
        return Decimal(text.replace(",", "").strip() or "0")
    except InvalidOperation:
        return Decimal(0)


def _entries(v: dict) -> list[dict]:
    e = v.get("ALLLEDGERENTRIES.LIST") or v.get("LEDGERENTRIES.LIST") or []
    return e if isinstance(e, list) else [e]


def voucher_total(v: dict) -> str:
    """Sum of the debit side, as shown on a Tally voucher."""
    tot = sum((abs(_amount(parse.text_of(e, "AMOUNT"))) for e in _entries(v) if isinstance(e, dict)
               and parse.text_of(e, "ISDEEMEDPOSITIVE").lower() == "yes"), Decimal(0))
    return f"{tot:.2f}" if tot else ""


class TallyConnector:
    key = "tally"

    def __init__(self, url: str = "http://127.0.0.1:9000", client: TallyClient | None = None) -> None:
        self.client = client or TallyClient(url)

    def status(self) -> dict:
        return self.client.status()

    def companies(self) -> list[dict]:
        out = []
        for c in parse.objects(self.client.post(requests.companies()), "COMPANY"):
            guid = parse.text_of(c, "GUID")
            if not guid:
                continue
            addr = c.get("ADDRESS.LIST", {})
            lines = addr.get("ADDRESS", []) if isinstance(addr, dict) else []
            out.append({
                "guid": guid, "number": parse.text_of(c, "COMPANYNUMBER"), "name": parse.name_of(c),
                "gstin": parse.text_of(c, "GSTREGNUMBER") or parse.text_of(c, "GSTREGISTRATIONNUMBER"),
                "state": parse.text_of(c, "STATENAME"),
                "books_from": parse.text_of(c, "BOOKSFROM") or parse.text_of(c, "STARTINGFROM"),
                "is_open": True,
                "details": {"mailing_name": parse.text_of(c, "MAILINGNAME"), "email": parse.text_of(c, "EMAIL"),
                            "phone": parse.text_of(c, "PHONENUMBER"), "pincode": parse.text_of(c, "PINCODE"),
                            "address": lines if isinstance(lines, list) else [lines]},
            })
        return out

    def master_types(self) -> list[str]:
        return [m.record_type for m in requests.MASTERS]

    def records(self, company: str, record_type: str, cursor: int | None, from_date: str = "", to_date: str = "") -> list[dict]:
        if record_type == "voucher":
            xml = requests.vouchers(company, from_date, to_date, cursor)
            return [self._voucher(v) for v in parse.objects(self.client.post(xml), "VOUCHER") if parse.text_of(v, "GUID")]
        spec = requests.MASTER_BY_TYPE[record_type]
        rows = parse.objects(self.client.post(requests.masters(spec, company, cursor)), spec.tally_type.upper())
        out = []
        for m in rows:
            guid = parse.text_of(m, "GUID")
            if not guid:
                continue
            out.append({"guid": guid, "master_id": parse.int_of(m, "MASTERID"), "alter_id": parse.int_of(m, "ALTERID"),
                        "name": parse.name_of(m)[:400],
                        "parent": parse.text_of(m, spec.parent_tag)[:300] if spec.parent_tag else "",
                        "amount": parse.text_of(m, spec.amount_tag)[:40] if spec.amount_tag else "", "body": m})
        return out

    @staticmethod
    def _voucher(v: dict) -> dict:
        d = parse.date_of(v, "DATE")
        return {"guid": parse.text_of(v, "GUID"), "master_id": parse.int_of(v, "MASTERID"),
                "alter_id": parse.int_of(v, "ALTERID"), "name": parse.text_of(v, "VOUCHERNUMBER")[:400],
                "parent": (parse.text_of(v, "VOUCHERTYPENAME") or str(v.get("@VCHTYPE", "")))[:300],
                "voucher_date": d.isoformat() if d else None, "amount": voucher_total(v), "body": v}

    def present_ids(self, company: str, record_type: str, from_date: str = "", to_date: str = "") -> list[int]:
        if record_type == "voucher":
            xml, tag = requests.voucher_ids(company, from_date, to_date), "VOUCHER"
        else:
            spec = requests.MASTER_BY_TYPE[record_type]
            xml, tag = requests.master_ids(spec.tally_type, company), spec.tally_type.upper()
        ids = (parse.int_of(o, "MASTERID") for o in parse.objects(self.client.post(xml), tag))
        return [i for i in ids if i is not None]

    def push(self, xml: str, action: str) -> dict:
        res = parse.import_result(self.client.post(xml))
        ok, msg = parse.import_ok(res, action)
        mid = res.get("LASTVCHID") or res.get("LASTMID")
        return {"ok": ok, "response": res, "error": "" if ok else msg,
                "master_id": int(mid) if isinstance(mid, int) and mid > 0 else None}
