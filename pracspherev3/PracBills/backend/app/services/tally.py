"""Import books from Tally (TallyPrime / Tally.ERP 9 XML exports).

Three kinds of export are read, in any combination:
- Day Book (Display > Day Book > Export, XML): every voucher with its ledger entries, narration and voucher type.
- Masters (Export > Masters, XML): ledgers with their group (`PARENT`) and opening balance, and the groups themselves.
- Trial Balance (Display > Trial Balance > Export, XML): used only to check that PracBills now agrees with Tally.

Each Tally voucher becomes one PracBills journal that keeps the Tally voucher type and number (Receipt 4 -> RCT-4) and
its narration; the Tally GUID is kept so importing the same file again adds nothing twice. Each Tally ledger becomes an
account in the chart of accounts. Its account type comes from its Tally group when the masters are in the file, otherwise
from its name (the person checks every guess on the preview before importing).

Tally signs amounts the other way round from a debit: a negative AMOUNT is a debit.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import err, fy_of, iso, money
from ..models import Account, Business, Journal, JournalLine
from . import ledger as G
from . import locks as L
from .gst import Z, r2

# Tally's 28 predefined groups (and common renames) -> PracBills account type
PRIMARY: dict[str, str] = {
    "capital account": "equity", "reserves & surplus": "equity", "retained earnings": "equity",
    "loans (liability)": "non_current_liability", "secured loans": "non_current_liability",
    "unsecured loans": "non_current_liability", "bank od a/c": "credit_card", "bank od accounts": "credit_card",
    "current liabilities": "other_current_liability", "duties & taxes": "other_current_liability",
    "provisions": "other_current_liability", "sundry creditors": "accounts_payable",
    "fixed assets": "fixed_asset", "investments": "other_asset", "misc. expenses (asset)": "other_asset",
    "current assets": "other_current_asset", "deposits (asset)": "other_current_asset",
    "loans & advances (asset)": "other_current_asset", "stock-in-hand": "stock", "sundry debtors": "accounts_receivable",
    "bank accounts": "bank", "cash-in-hand": "cash",
    "sales accounts": "income", "direct incomes": "income", "income (direct)": "income",
    "indirect incomes": "other_income", "income (indirect)": "other_income",
    "purchase accounts": "cost_of_goods_sold", "direct expenses": "cost_of_goods_sold", "expenses (direct)": "cost_of_goods_sold",
    "indirect expenses": "expense", "expenses (indirect)": "expense",
    "suspense a/c": "other_current_liability", "branch / divisions": "other_liability",
    "primary": "other_current_liability",
}
PREFIX = {"receipt": "RCT", "payment": "PMT", "journal": "JV", "sales": "SAL", "purchase": "PUR", "contra": "CTR",
          "credit note": "CN", "debit note": "DN", "payroll": "PAY", "memorandum": "MEM", "reversing journal": "RJV"}
# name guesses, first match wins; used only when the export has no masters
GUESS: tuple[tuple[str, str], ...] = (
    (r"profit\s*&\s*loss|retained", "equity"),
    (r"share\s*capital|capital account|^capital", "equity"),
    (r"\bbank\b|idfc|hdfc|icici|\bsbi\b|axis|kotak|canara|\byes bank|indusind|federal|\bpnb\b|union bank|current a/?c|savings a/?c", "bank"),
    (r"\bcash\b", "cash"),
    (r"deferred tax asset|dta\b", "other_asset"),
    (r"deferred tax liab", "non_current_liability"),
    (r"payable|provision|outstanding|creditor|\bdue\b|tds\b|gst\b|cgst|sgst|igst|epf payable|esi payable|edli payable", "other_current_liability"),
    (r"loan from|unsecured loan|secured loan", "non_current_liability"),
    (r"receivable|debtor|advance to|prepaid|deposit|tds receivable|advance tax", "other_current_asset"),
    (r"furniture|computer|equipment|machinery|vehicle|building|land|laptop", "fixed_asset"),
    (r"misc\.? income|interest income|other income|indirect income|discount received|round(ed)? off income", "other_income"),
    (r"sales|revenue|income|fees received|digital marketing$", "income"),
    (r"purchase", "cost_of_goods_sold"),
    (r"exp\b|exp\.|expense|salary|wages|bonus|fee\b|fees\b|charges|rent|damages|interest on|depreciation|deff?er+ed tax$|"
     r"contribution|admin|commission|travel|telephone|internet|printing|repairs|insurance|audit", "expense"),
)


@dataclass
class TLine:
    ledger: str
    amount: Decimal  # + debit, - credit


@dataclass
class TVoucher:
    guid: str
    date: date
    vtype: str
    number: str
    narration: str
    party: str
    lines: list[TLine] = field(default_factory=list)
    cancelled: bool = False
    optional: bool = False

    @property
    def total(self) -> Decimal:
        return sum((ln.amount for ln in self.lines if ln.amount > 0), Z)

    @property
    def difference(self) -> Decimal:
        return sum((ln.amount for ln in self.lines), Z)


@dataclass
class TLedger:
    name: str
    parent: str = ""
    opening: Decimal = Z  # + debit


@dataclass
class TallyData:
    company: str = ""
    vouchers: list[TVoucher] = field(default_factory=list)
    ledgers: dict[str, TLedger] = field(default_factory=dict)
    groups: dict[str, str] = field(default_factory=dict)  # group -> parent
    tb: dict[str, Decimal] = field(default_factory=dict)  # ledger -> closing (+ debit), from a Trial Balance export
    kinds: set[str] = field(default_factory=set)


def _text(data: bytes) -> str:
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        t = data.decode("utf-16")
    elif data[:3] == b"\xef\xbb\xbf":
        t = data[3:].decode("utf-8", "replace")
    else:
        try:
            t = data.decode("utf-8")
        except UnicodeDecodeError:
            t = data.decode("utf-16", "replace") if b"\x00" in data[:200] else data.decode("latin-1")
    # Tally writes control characters as numeric entities that XML 1.0 refuses (&#4; ...)
    t = re.sub(r"&#(?:[0-8]|1[0-9]|2[0-9]|3[01]|x[0-1]?[0-9a-fA-F]);", "", t)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)


def _dec(v: str | None) -> Decimal:
    if not v:
        return Z
    s = re.sub(r"[^0-9.\-]", "", v.split("@")[0].replace(",", ""))  # "100.00 Dr" style amounts are not used; plain numbers
    try:
        return Decimal(s) if s not in ("", "-", ".") else Z
    except InvalidOperation:
        return Z


def _date(v: str | None) -> date | None:
    if v and re.fullmatch(r"\d{8}", v.strip()):
        s = v.strip()
        return date(int(s[:4]), int(s[4:6]), int(s[6:]))
    return None


def _yes(v: str | None) -> bool:
    return (v or "").strip().lower() == "yes"


def parse(data: bytes) -> TallyData:
    try:
        root = ET.fromstring(_text(data))
    except ET.ParseError as e:
        raise err(422, "not_tally_xml", f"This file is not a Tally XML export ({e})") from e
    out = TallyData()
    company = root.find(".//SVCURRENTCOMPANY")
    out.company = (company.text or "").strip() if company is not None else ""
    for g in root.iter("GROUP"):
        name = (g.get("NAME") or g.findtext("NAME") or "").strip()
        if name:
            out.groups[name] = (g.findtext("PARENT") or "").strip()
            out.kinds.add("masters")
    for lg in root.iter("LEDGER"):
        name = (lg.get("NAME") or lg.findtext("NAME") or "").strip()
        if name:
            out.ledgers[name] = TLedger(name, (lg.findtext("PARENT") or "").strip(), -_dec(lg.findtext("OPENINGBALANCE")))
            out.kinds.add("masters")
    for v in root.iter("VOUCHER"):
        d = _date(v.findtext("DATE"))
        if d is None:
            continue
        vt = (v.get("VCHTYPE") or v.findtext("VOUCHERTYPENAME") or "Journal").strip()
        tv = TVoucher(guid=(v.findtext("GUID") or "").strip(), date=d, vtype=vt,
                      number=(v.findtext("VOUCHERNUMBER") or "").strip(),
                      narration=(v.findtext("NARRATION") or "").strip(),
                      party=(v.findtext("PARTYLEDGERNAME") or "").strip(),
                      cancelled=_yes(v.findtext("ISCANCELLED")) or _yes(v.findtext("ISDELETED")),
                      optional=_yes(v.findtext("ISOPTIONAL")))
        for tag in ("ALLLEDGERENTRIES.LIST", "LEDGERENTRIES.LIST"):
            for le in v.findall(tag):  # direct children only (inventory entries carry their own lists)
                name = (le.findtext("LEDGERNAME") or "").strip()
                amt = -_dec(le.findtext("AMOUNT"))
                if name and amt:
                    tv.lines.append(TLine(name, amt))
        # item invoices keep the sales / purchase ledger inside each stock line's accounting allocations
        for tag in ("ALLINVENTORYENTRIES.LIST", "INVENTORYENTRIES.LIST"):
            for ie in v.findall(tag):
                for aa in ie.findall("ACCOUNTINGALLOCATIONS.LIST"):
                    name = (aa.findtext("LEDGERNAME") or "").strip()
                    amt = -_dec(aa.findtext("AMOUNT"))
                    if name and amt:
                        tv.lines.append(TLine(name, amt))
        if not tv.guid:
            tv.guid = f"{vt}|{tv.number}|{iso(d)}|{r2(tv.total)}"
        out.vouchers.append(tv)
        out.kinds.add("daybook")
        for ln in tv.lines:
            out.ledgers.setdefault(ln.ledger, TLedger(ln.ledger))
    # Trial Balance display export: DSPACCNAME / DSPACCINFO pairs
    names = [(n.findtext("DSPDISPNAME") or "").strip() for n in root.iter("DSPACCNAME")]
    infos = list(root.iter("DSPACCINFO"))
    for name, info in zip(names, infos):
        dr = _dec(info.findtext("DSPCLDRAMT/DSPCLDRAMTA"))
        cr = _dec(info.findtext("DSPCLCRAMT/DSPCLCRAMTA"))
        out.tb[name] = -(dr + cr) if (dr or cr) else Z  # Tally shows debit as negative, credit as positive
        out.kinds.add("trial_balance")
    if not out.kinds:
        raise err(422, "not_tally_xml", "No vouchers, ledgers or trial balance found in this file")
    return out


def primary_of(data: TallyData, group: str) -> str:
    seen = set()
    g = group
    while g and g.lower() not in PRIMARY and g in data.groups and g not in seen:
        seen.add(g)
        g = data.groups[g]
    return g


def guess_type(data: TallyData, name: str) -> tuple[str, str]:
    """(account type, why)."""
    lg = data.ledgers.get(name)
    if lg and lg.parent:
        prim = primary_of(data, lg.parent)
        if prim.lower() in PRIMARY:
            return PRIMARY[prim.lower()], f"Tally group {lg.parent}"
    # a party on a sales / receipt voucher that is not a bank or cash ledger is a customer
    low = name.lower()
    for pat, typ in GUESS:
        if re.search(pat, low):
            return typ, "from the ledger name"
    for v in data.vouchers:
        if v.party == name and v.vtype.lower() in ("sales", "receipt", "credit note"):
            return "accounts_receivable", "party on sales / receipt vouchers"
        if v.party == name and v.vtype.lower() in ("purchase", "payment", "debit note"):
            return "accounts_payable", "party on purchase / payment vouchers"
    return "other_current_liability", "not recognised: check it"


def voucher_number(vtype: str, number: str) -> str:
    p = PREFIX.get(vtype.lower(), re.sub(r"[^A-Z]", "", vtype.upper())[:3] or "VCH")
    return f"{p}-{number}" if number else p


def preview(db: Session, b: Business, data: TallyData) -> dict[str, Any]:
    accts = {a.name.lower(): a for a in db.scalars(select(Account).where(Account.business_id == b.id))}
    done = set(db.scalars(select(Journal.source_ref).where(Journal.business_id == b.id, Journal.source == "tally")))
    used = {ln.ledger for v in data.vouchers for ln in v.lines} | {n for n, lg in data.ledgers.items() if lg.opening}
    ledgers = []
    for name in sorted(used, key=str.lower):
        typ, why = guess_type(data, name)
        a = accts.get(name.lower())
        lg = data.ledgers.get(name)
        ledgers.append({"ledger": name, "group": lg.parent if lg else "", "opening": money(lg.opening) if lg else "0.00",
                        "account_id": str(a.id) if a else None, "account": a.name if a else None,
                        "account_type": a.account_type if a else typ, "why": "existing account" if a else why})
    vouchers = []
    for v in sorted(data.vouchers, key=lambda x: (x.date, x.vtype, x.number)):
        problem = ("cancelled" if v.cancelled else "optional" if v.optional else
                   "not balanced" if r2(v.difference) else "no entries" if not v.lines else "")
        vouchers.append({"guid": v.guid, "date": iso(v.date), "voucher_type": v.vtype, "number": v.number,
                         "pracbills_number": voucher_number(v.vtype, v.number), "narration": v.narration,
                         "amount": money(v.total), "already": v.guid in done, "skip_reason": problem,
                         "lines": [{"ledger": ln.ledger, "debit": money(ln.amount) if ln.amount > 0 else None,
                                    "credit": money(-ln.amount) if ln.amount < 0 else None} for ln in v.lines]})
    dates = [v.date for v in data.vouchers]
    by_type: dict[str, int] = {}
    for v in data.vouchers:
        by_type[v.vtype] = by_type.get(v.vtype, 0) + 1
    return {"company": data.company, "kinds": sorted(data.kinds), "ledgers": ledgers, "vouchers": vouchers,
            "summary": {"vouchers": len(data.vouchers), "new": sum(1 for x in vouchers if not x["already"] and not x["skip_reason"]),
                        "already": sum(1 for x in vouchers if x["already"]),
                        "skipped": sum(1 for x in vouchers if x["skip_reason"] and not x["already"]),
                        "by_type": by_type, "from": iso(min(dates)) if dates else None, "to": iso(max(dates)) if dates else None,
                        "openings": sum(1 for lg in data.ledgers.values() if lg.opening),
                        "new_accounts": sum(1 for x in ledgers if not x["account_id"])}}


def run_import(db: Session, b: Business, data: TallyData, mapping: dict[str, dict[str, str]], user_name: str,
               opening_date: date | None = None) -> dict[str, Any]:
    """Create the missing accounts, an opening-balance journal (masters with opening balances) and one journal per new
    voucher. `mapping`: ledger -> {"account_id"} or {"account_type"} (from the preview, after the person's changes)."""
    G.ensure_chart(db, b)
    accts = {a.name.lower(): a for a in db.scalars(select(Account).where(Account.business_id == b.id))}
    by_id = {str(a.id): a for a in accts.values()}
    done = set(db.scalars(select(Journal.source_ref).where(Journal.business_id == b.id, Journal.source == "tally")))
    resolved: dict[str, Account] = {}
    created = 0

    def account_for(name: str) -> Account:
        nonlocal created
        if name in resolved:
            return resolved[name]
        m = mapping.get(name) or {}
        a = by_id.get(m.get("account_id") or "") or accts.get(name.lower())
        if a is None:
            typ = m.get("account_type") or guess_type(data, name)[0]
            if typ not in G.ACCOUNT_TYPES:
                raise err(422, "invalid_account_type", f"{name}: unknown account type {typ}")
            a = Account(tenant_id=b.tenant_id, business_id=b.id, name=name[:150], account_type=typ,
                        description=f"Imported from Tally ledger {name}" + (f" (group {data.ledgers[name].parent})"
                                                                           if name in data.ledgers and data.ledgers[name].parent else ""))
            db.add(a)
            db.flush()
            accts[name.lower()] = a
            created += 1
        resolved[name] = a
        return a

    def next_seq(fy: str) -> int:
        return (db.scalar(select(func.max(Journal.seq)).where(Journal.business_id == b.id, Journal.fy == fy)) or 0) + 1

    def add_journal(d: date, vtype: str, number: str, notes: str, ref: str, lines: list[TLine], source_ref: str) -> Journal:
        L.check(b, "accountant", d)
        fy = fy_of(d)
        j = Journal(tenant_id=b.tenant_id, business_id=b.id, fy=fy, seq=next_seq(fy), number=number[:40], journal_date=d,
                    reference=ref[:120], notes=notes or f"Tally {vtype} {number}", reporting_method="both",
                    status="published", created_by=user_name, voucher_type=vtype[:40], source="tally",
                    source_ref=source_ref[:120])
        total = Z
        for i, ln in enumerate(lines):
            amt = r2(ln.amount)
            j.lines.append(JournalLine(position=i, account_id=account_for(ln.ledger).id, description="",
                                       debit=amt if amt > 0 else Z, credit=-amt if amt < 0 else Z))
            total += amt if amt > 0 else Z
        j.total = total
        db.add(j)
        db.flush()
        return j

    added, skipped = [], []
    openings = [TLine(lg.name, lg.opening) for lg in data.ledgers.values() if lg.opening]
    if openings:
        key = f"opening|{data.company}"
        if key not in done:
            diff = sum((ln.amount for ln in openings), Z)
            if diff:
                openings.append(TLine("Opening Balance Offset", -diff))
                mapping.setdefault("Opening Balance Offset", {"account_type": "equity"})
            od = opening_date or min((v.date for v in data.vouchers), default=date.today())
            j = add_journal(od, "Opening Balance", "OPB-1", "Opening balances imported from Tally", "Tally opening balances",
                            openings, key)
            added.append(j.number)
    for v in sorted(data.vouchers, key=lambda x: (x.date, x.vtype, int(x.number) if x.number.isdigit() else 0, x.number)):
        if v.guid in done:
            skipped.append({"number": voucher_number(v.vtype, v.number), "reason": "already imported"})
            continue
        if v.cancelled or v.optional or not v.lines or r2(v.difference):
            skipped.append({"number": voucher_number(v.vtype, v.number),
                            "reason": "cancelled" if v.cancelled else "optional" if v.optional else "not balanced"})
            continue
        j = add_journal(v.date, v.vtype, voucher_number(v.vtype, v.number), v.narration,
                        f"Tally {v.vtype} No. {v.number}", v.lines, v.guid)
        done.add(v.guid)
        added.append(j.number)
    return {"journals": len(added), "accounts_created": created, "skipped": skipped, "numbers": added}


def verify(db: Session, b: Business, data: TallyData, upto: date, period_from: date | None = None) -> dict[str, Any]:
    """Closing balance of each Tally ledger in a Trial Balance export against the PracBills account of the same name.

    Tally's Trial Balance for a period shows balance-sheet ledgers to date and income / expense ledgers for the period
    only, with the earlier years' result on "Profit & Loss A/c"; `period_from` (the start of that period, the financial
    year by default) makes the comparison the same way."""
    if not data.tb:
        raise err(422, "no_trial_balance", "This file has no Tally Trial Balance")
    start = period_from or date(int(fy_of(upto)[:4]), 4, 1)
    ps = G.postings(db, b, upto)
    to_date, in_period = G.balances(ps), G.balances(ps, start, upto)
    rows_accts = list(db.scalars(select(Account).where(Account.business_id == b.id)))
    accts = {a.name.lower(): a for a in rows_accts}
    earlier_result = sum((to_date.get(a.id, Z) - in_period.get(a.id, Z) for a in rows_accts
                          if G.group_of(a.account_type) in G.PL_GROUPS), Z)
    rows, bad = [], 0
    for name, tally in data.tb.items():
        a = accts.get(name.lower())
        if a is not None:
            ours = in_period.get(a.id, Z) if G.group_of(a.account_type) in G.PL_GROUPS else to_date.get(a.id, Z)
        elif re.search(r"profit\s*&\s*loss", name.lower()):
            ours = earlier_result
        else:
            ours = None
        diff = (ours - tally) if ours is not None else tally
        ok = ours is not None and not r2(diff)
        bad += 0 if ok else 1
        rows.append({"ledger": name, "tally": money(tally), "pracbills": money(ours) if ours is not None else None,
                     "difference": money(diff), "ok": ok, "account_id": str(a.id) if a else None})
    return {"as_on": iso(upto), "period_from": iso(start), "rows": rows, "agree": bad == 0, "differences": bad}
