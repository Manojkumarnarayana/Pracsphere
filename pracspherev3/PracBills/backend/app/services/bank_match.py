"""Matching engine (Banking 2.0, BK2-03): which book records a statement line could be, scored and explained.

Deterministic code only. Each candidate has a level, a score 0-100 and the reasons in plain words:
- Level 1 (exact): the line's UTR / RRN / cheque number is the record's reference, same direction, same amount, and only
  one record carries it. Only these are linked by "Approve exact matches".
- Level 2 (strong): same amount within the window plus a sign it is the same one: a remembered counterparty points to the
  record's party (or category / account), the narration names the record's party or carries its number (or the number of
  a bill it settles), or the references partly match. Ranked by date distance.
- Level 3 (group / settlement / partial): up to 8 open records of one party (or of one day, for a card settlement) that add
  up to the line, or to more than the line within the fee tolerance (setting `banking.fee_tolerance_pct`, default 3%) where
  the shortfall is the bank's deduction; or one record larger than the line, with a sign it is the same, linked for part.
- Level 4 (amount only): the same amount and nothing else; offered, never picked for the person.
No candidate at all is "No existing entry found". A record already linked in full is never offered; same-amount
candidates on one day are marked as a tie and shown side by side.

Nothing here writes: linking is `services/banking.link` (I4, I5).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..deps import iso, money
from ..models import BankAccount, BankCounterparty, BankStatementLine, Business, Document, PaymentAllocation
from . import banking as BK
from . import settings as S
from .gst import Z

DEFAULT_DAYS = 10
MAX_GROUP = 8  # records in one group
POOL = 40  # records searched per party or day (nearest in date first)
NODE_BUDGET = 20000  # subset-sum steps per pool: the search stops early rather than run long
STOP_WORDS = {"the", "and", "m", "s", "ms", "mr", "mrs", "shri", "sri", "smt", "traders", "trading", "enterprises",
              "enterprise", "private", "pvt", "limited", "ltd", "llp", "co", "company", "india", "industries", "agencies",
              "services", "solutions", "store", "stores"}
SETTLED_ON = re.compile(r"SET_[0-9X]+_(\d{2})(\d{2})(\d{2})")
LEVEL_LABELS = {1: "Exact", 2: "Strong", 3: "Group", 4: "Amount only"}


def _norm_ref(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def tolerance_pct(b: Business) -> Decimal:
    """How much less than its records a settlement may credit (or more a payment may debit) as the bank's fee, in %:
    setting `banking.fee_tolerance_pct`, default 3, kept between 0 and 20."""
    try:
        pct = Decimal(str(S.get(b)["banking"].get("fee_tolerance_pct", "3")))
    except (ArithmeticError, ValueError):
        pct = Decimal("3")
    return max(Z, min(pct, Decimal("20")))


@dataclass
class Rec:
    """A book record with what is still open of it on this bank."""

    t: BK.BookTxn
    left: Decimal  # not yet linked to statement lines (positive)
    linked: Decimal  # already linked (positive)
    refs: set[str] = field(default_factory=set)
    numbers: list[str] = field(default_factory=list)  # its own number and the numbers of the bills it settles

    @property
    def sign(self) -> int:
        return 1 if self.t.amount > 0 else -1


class Context:
    """What matching needs about one bank account, read once for many lines (the statement list, Approve exact)."""

    def __init__(self, db: Session, b: Business, bank: BankAccount) -> None:
        self.db, self.b, self.bank = db, b, bank
        taken = BK.linked_amounts(db, bank)
        alloc: dict[str, list[str]] = {}
        for pid, num in db.execute(select(PaymentAllocation.payment_id, Document.number)
                                   .join(Document, Document.id == PaymentAllocation.document_id)
                                   .where(Document.business_id == b.id)):
            alloc.setdefault(str(pid), []).append(num)
        self.recs: list[Rec] = []
        for t in BK.reconcilable(db, b, bank):  # book records and items outstanding at the opening date (BK2-06)
            if not t.amount:
                continue
            linked = abs(taken.get(t.key, Z))
            left = abs(t.amount) - linked
            if left <= 0:
                continue  # linked in full: never offered again
            refs = {_norm_ref(t.reference)} if len(_norm_ref(t.reference)) >= 6 else set()
            nums = [n for n in [t.number, *alloc.get(t.id or "", [])] if n]
            self.recs.append(Rec(t, left, linked, refs, nums))
        self.memory: dict[tuple[str, str], set[str]] = {}
        for c in db.scalars(select(BankCounterparty).where(BankCounterparty.business_id == b.id,
                                                           BankCounterparty.disabled.is_(False))):
            tg: set[str] = set()
            if c.party_id:
                tg.add(f"party:{c.party_id}")
            if c.category_id:
                tg.add(f"category:{c.category_id}")
            if c.account_id:
                tg.add(f"account:{c.account_id}")
            if c.own_bank_account_id:
                tg.add(f"bank:{c.own_bank_account_id}")
            self.memory[(c.identifier_type, c.identifier)] = tg
        self.tolerance = tolerance_pct(b) / 100

    def take(self, key: str, amount: Decimal) -> None:
        """After a link: that much of the record is no longer open."""
        for r in list(self.recs):
            if r.t.key == key:
                r.left -= abs(amount)
                r.linked += abs(amount)
                if r.left <= 0:
                    self.recs.remove(r)


# ---------------------------------------------------------------- signals
def _line_refs(ln: BankStatementLine, p: dict[str, Any]) -> set[str]:
    out = {_norm_ref(x) for x in (ln.reference, p.get("utr") or "")}
    return {x for x in out if len(x) >= 6}


def _partial_ref(a: set[str], b: set[str]) -> str:
    for x in a:
        for y in b:
            if x != y and (x in y or y in x or (len(x) >= 8 and len(y) >= 8 and x[-6:] == y[-6:])):
                return y
    return ""


def _names_party(party: str, text: str) -> bool:
    """Does the narration name the record's party? The whole name run together, or its first distinctive word."""
    words = [w for w in _words(party) if w not in STOP_WORDS]
    if not words:
        return False
    tw = _words(text)
    compact, joined = "".join(words), "".join(tw)
    if len(compact) >= 5 and compact in joined:
        return True
    return len(words[0]) >= 4 and words[0] in tw


def _carries_number(num: str, text_upper: str) -> bool:
    n = _norm_ref(num)
    if len(n) < 4 or not re.search(r"\d", n):
        return False
    pat = r"(?<![A-Z0-9])" + r"[^A-Z0-9]*".join(re.escape(c) for c in n) + r"(?![0-9])"
    return re.search(pat, text_upper) is not None


def inr(v: Decimal) -> str:
    """An amount in reasons as people read it: Indian digit grouping (12,34,567.89)."""
    neg, txt = v < 0, f"{abs(v):.2f}"
    whole, frac = txt.split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = f"{head},{tail}"
    return f"{'-' if neg else ''}{whole}.{frac}"


def _days(d: int) -> str:
    return "same day" if d == 0 else f"{d} day{'s' if d != 1 else ''} apart"


# ---------------------------------------------------------------- candidates
def candidates(db: Session, b: Business, ln: BankStatementLine, *, days: int = DEFAULT_DAYS, ctx: Context | None = None,
               groups: bool = True, budget: int = NODE_BUDGET) -> list[dict[str, Any]]:
    """Scored candidates for one statement line, best first (see the module notes). `groups` adds Level 3 groups."""
    bank = db.get(BankAccount, ln.bank_account_id)
    ctx = ctx or Context(db, b, bank)
    amt = BK.line_amount(ln)
    want, need = (1 if amt > 0 else -1), abs(amt)
    p = BK.parsed_of(ln)
    text = " ".join(x for x in (ln.description, ln.reference, p.get("counterparty") or "", p.get("note") or "") if x)
    upper = text.upper()
    refs = _line_refs(ln, p)
    ident = p.get("identifier")
    remembered = ctx.memory.get((ident["type"], ident["value"]), set()) if ident else set()
    shown = BK._ident_text(ident) if ident else ""

    singles: list[dict[str, Any]] = []
    for r in ctx.recs:
        if r.sign != want:
            continue
        dd = abs((r.t.d - ln.line_date).days)
        exact_ref = bool(refs & r.refs)
        opening_item = r.t.kind == "opening_item"
        if dd > (BK.OPENING_ITEM_DAYS if opening_item else BK.MAX_MATCH_DAYS if exact_ref else days):
            continue
        reasons: list[str] = []
        bonus = 0
        if opening_item:  # listed by a person as outstanding at the opening date: the bank clears it late by nature
            reasons.append("Outstanding at the opening date")
            bonus = 80
        if exact_ref:
            reasons.append(f"Reference {next(iter(refs & r.refs))} is on both")
        part = "" if exact_ref else _partial_ref(refs, r.refs)
        if part:
            reasons.append(f"The references partly match ({r.t.reference})")
            bonus = max(bonus, 85)
        if remembered & set(r.t.targets):
            reasons.append(f"{shown} is remembered as {r.t.party or 'this record'}" + (" (masked UPI ID: check)" if ident and ident.get("masked") else ""))
            bonus = max(bonus, 80 if ident and ident.get("masked") else 90)
        if r.t.party and _names_party(r.t.party, text):
            reasons.append(f"The narration names {r.t.party}")
            bonus = max(bonus, 82)
        num = next((n for n in r.numbers if _carries_number(n, upper)), "")
        if num:
            reasons.append(f"The narration carries {num}")
            bonus = max(bonus, 85)
        signal = bool(exact_ref or bonus)
        if r.left == need:
            if r.linked:
                reasons.append(f"{inr(r.linked)} of it is already linked to another line; {inr(r.left)} is open")
            if exact_ref:
                level, score = 1, 100
            elif bonus:
                level, score = 2, max(60, min(95, bonus + min(len(reasons) - 1, 2) * 3) - dd)
            else:
                level, score = 4, max(20, 50 - 2 * dd)
            reasons.append(f"Same amount, {_days(dd)}")
            singles.append(_single(r, ln, need, level, score, reasons, dd, partial=False))
        elif r.left > need and signal:
            reasons.append(f"Links {inr(need)} of {inr(r.left)} open; {inr(r.left - need)} stays open for another "
                           f"line ({_days(dd)})")
            singles.append(_single(r, ln, need, 3, max(40, 70 - dd), reasons, dd, partial=True))

    # Level 1 needs exactly one record with the reference; more than one is a tie for the person to pick
    l1 = [c for c in singles if c["level"] == 1]
    if len(l1) > 1:
        for c in l1:
            c["level"], c["score"] = 2, 90
            c["reasons"].append(f"{len(l1)} entries carry this reference: check which one")
    # same amount on one day: shown side by side, never picked for the person
    by_day: dict[tuple[str | None, int], list[dict[str, Any]]] = {}
    for c in singles:
        if not c["partial"] and c["level"] > 1:
            by_day.setdefault((c["date"], c["level"]), []).append(c)
    for same in by_day.values():
        if len(same) > 1:
            for c in same:
                c["tie"] = True
                c["reasons"].append("Another entry has the same amount on the same day: check which one")

    found: list[dict[str, Any]] = list(singles)
    if groups and not any(c["level"] == 1 for c in singles):
        found += _groups(ctx, ln, p, want, need, days, budget)
    found.sort(key=lambda c: (c["level"], -c["score"], c["days_apart"]))
    return found


def _single(r: Rec, ln: BankStatementLine, need: Decimal, level: int, score: int, reasons: list[str], dd: int, *,
            partial: bool) -> dict[str, Any]:
    return {**r.t.out(), "type": "partial" if partial else "single", "level": level, "level_label": LEVEL_LABELS[level]
            if not partial else "Partial", "score": int(score), "reasons": reasons, "days_apart": dd,
            "link_amount": money(need), "open_amount": money(r.left), "linked_amount": money(r.linked),
            "partial": partial, "tie": False, "fee": None, "links": [{"key": r.t.key, "amount": money(need)}]}


def _settled_on(ln: BankStatementLine) -> date | None:
    m = SETTLED_ON.search((ln.description or "").upper())
    if not m:
        return None
    try:
        return datetime.strptime("".join(m.groups()), "%d%m%y").date()
    except ValueError:
        return None


def _groups(ctx: Context, ln: BankStatementLine, p: dict[str, Any], want: int, need: Decimal, days: int,
            budget: int) -> list[dict[str, Any]]:
    """Level 3: several open records of one party (or one day, for a card settlement) adding up to the line, or to more
    than it within the fee tolerance. Bounded: the nearest POOL records per pool, groups of up to MAX_GROUP, NODE_BUDGET
    steps per search, and at most three groups."""
    near = [r for r in ctx.recs if r.sign == want and abs((r.t.d - ln.line_date).days) <= days]
    pools: list[tuple[str, list[Rec]]] = []
    if p.get("channel") == "card_settlement":
        on = _settled_on(ln)
        dates = [on] if on else sorted({r.t.d for r in near if r.t.d <= ln.line_date}, reverse=True)
        for d in dates:
            day = [r for r in ctx.recs if r.sign == want and r.t.d == d]
            if day:
                pools.append((f"Card sales of {d.strftime('%d-%m-%Y')}", day))
    else:
        by_party: dict[str, list[Rec]] = {}
        for r in near:
            pk = next((x for x in r.t.targets if x.startswith("party:")), "") or (" ".join(_words(r.t.party)))
            if pk:
                by_party.setdefault(pk, []).append(r)
        for recs in by_party.values():
            if len(recs) > 1 or recs[0].left != need:
                pools.append((recs[0].t.party or "One party", recs))
    cents = int(need * 100)
    if want > 0:  # a deposit short of the records: the bank kept its fee
        fee_lo, fee_hi = cents + 1, int((need / (1 - ctx.tolerance) * 100).to_integral_value(ROUND_FLOOR)) if ctx.tolerance < 1 else cents
    else:  # a withdrawal larger than the records: the bank added its fee
        fee_lo, fee_hi = int((need / (1 + ctx.tolerance) * 100).to_integral_value(ROUND_CEILING)), cents - 1
    out: list[dict[str, Any]] = []
    seen: set[frozenset[str]] = set()
    for title, pool in pools:
        pool = sorted(pool, key=lambda r: (abs((r.t.d - ln.line_date).days), r.t.number))[:POOL]
        amts = [int(r.left * 100) for r in pool]
        hits = [(ix, s) for ix, s in _subsets(amts, cents, cents, MAX_GROUP, budget, 3) if len(ix) >= 2]
        if not hits and ctx.tolerance > 0 and fee_lo <= fee_hi:
            hits = _subsets(amts, fee_lo, fee_hi, MAX_GROUP, budget, 3)
        for ix, total in hits:
            keyset = frozenset(pool[i].t.key for i in ix)
            if keyset in seen:
                continue
            seen.add(keyset)
            out.append(_group(ctx, ln, title, [pool[i] for i in ix], Decimal(total) / 100, need, want))
    out.sort(key=lambda c: (-c["score"], c["days_apart"]))
    return out[:3]


def _group(ctx: Context, ln: BankStatementLine, title: str, recs: list[Rec], total: Decimal, need: Decimal,
           want: int) -> dict[str, Any]:
    recs = sorted(recs, key=lambda r: (r.t.d, r.t.number))
    fee = (total - need) if want > 0 else (need - total)
    dd = max(abs((r.t.d - ln.line_date).days) for r in recs)
    parties = sorted({r.t.party for r in recs if r.t.party})
    reasons = [f"{len(recs)} entr{'y' if len(recs) == 1 else 'ies'} ({title}) add up to {inr(total)}"]
    if fee:
        pct = (fee / total * 100).quantize(Decimal("0.01"))
        reasons.append(f"The bank {'credited' if want > 0 else 'debited'} {inr(need)}: {inr(fee)} ({pct}%) "
                       f"{'less' if want > 0 else 'more'}, recorded as the bank's fee (GST on it is usually 18%)")
        score = max(40, 70 - dd)
    else:
        reasons.append("Exactly the line's amount")
        score = max(50, 80 - dd)
    keys = [r.t.key for r in recs]
    return {"key": "group:" + ",".join(sorted(keys)), "type": "group", "kind": "group", "id": None, "level": 3,
            "level_label": "Settlement" if fee else "Group", "score": int(score), "reasons": reasons, "days_apart": dd,
            "date": iso(min(r.t.d for r in recs)), "label": f"{len(recs)} entries", "number": "",
            "party": ", ".join(parties[:3]) + (" ..." if len(parties) > 3 else ""), "note": "",
            "amount": money(want * total), "deposit": money(total) if want > 0 else None,
            "withdrawal": money(total) if want < 0 else None, "link_amount": money(total), "partial": False, "tie": False,
            "fee": {"amount": money(fee), "tax_rate": "18"} if fee else None,
            "items": [{**r.t.out(), "link_amount": money(r.left)} for r in recs],
            "links": [{"key": r.t.key, "amount": money(r.left)} for r in recs]}


def _subsets(amts: list[int], lo: int, hi: int, max_size: int, budget: int, limit: int) -> list[tuple[tuple[int, ...], int]]:
    """Subsets of `amts` (positive cents) of up to `max_size` items whose sum is within [lo, hi]: depth-first over the
    amounts largest first, pruned when the sum passes `hi` or cannot reach `lo`; stops at `limit` results or `budget`
    steps. A found subset is not extended (the smallest sets come first)."""
    order = sorted(range(len(amts)), key=lambda i: -amts[i])
    a = [amts[i] for i in order]
    suffix = [0] * (len(a) + 1)
    for i in range(len(a) - 1, -1, -1):
        suffix[i] = suffix[i + 1] + a[i]
    res: list[tuple[tuple[int, ...], int]] = []
    steps = 0
    chosen: list[int] = []

    def dfs(start: int, cur: int) -> bool:
        nonlocal steps
        for j in range(start, len(a)):
            steps += 1
            if steps > budget or len(res) >= limit:
                return True
            if cur + suffix[j] < lo:
                return False  # the rest cannot reach the target
            nxt = cur + a[j]
            if nxt > hi:
                continue
            chosen.append(j)
            if nxt >= lo:
                res.append((tuple(sorted(order[k] for k in chosen)), nxt))
            elif len(chosen) < max_size and dfs(j + 1, nxt):
                chosen.pop()
                return True
            chosen.pop()
        return False

    dfs(0, 0)
    return res


def summary(cands: list[dict[str, Any]]) -> dict[str, Any]:
    """For the statement list: how many candidates, the best level, and the one exact match if there is one."""
    l1 = [c for c in cands if c["level"] == 1]
    return {"count": len(cands), "best_level": cands[0]["level"] if cands else None,
            "best_label": cands[0]["level_label"] if cands else None,
            "exact": l1[0]["key"] if len(l1) == 1 else None}
