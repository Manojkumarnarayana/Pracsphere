"""Audit sampling (gap1 P2-04) as pure functions: population parsing, sample size, reproducible selection.

Reference: SA 530 "Audit Sampling" (ICAI) for the methods (statistical: random, systematic, monetary-unit; and
non-statistical judgemental selection) and for recording the sample design. The numeric factors below are the usual
Poisson / AICPA "Audit Sampling" audit-guide factors. They are cited, **unverified** and never final: a professional signs
them off before they are relied on (spec/09 OQ-P204-1). The auditor can always enter a size of their own; the size used
and its basis are recorded on the sample.

Reproducibility: the selection is a function of (population rows, method, parameters, seed) only. The generator is
Python's `random.Random(seed)` (Mersenne Twister, algorithm id below); the same inputs always give the same selections.
"""
from __future__ import annotations

import csv
import hashlib
import io
import math
import random
import secrets
from decimal import Decimal, InvalidOperation
from typing import Any

ALGORITHM = "py-mt19937-v1"
MAX_ROWS = 20_000
MAX_BYTES = 5 * 1024 * 1024
UNVERIFIED = "Factors cited from the AICPA Audit Sampling guide (Poisson) and SA 530; unverified, not final."

# Confidence (reliability) factors for zero expected errors / deviations: -ln(1 - confidence), Poisson.
CONFIDENCE_FACTORS = {"80": Decimal("1.61"), "90": Decimal("2.31"), "95": Decimal("3.00")}
# Expansion factors applied to expected misstatement in monetary-unit sampling (AICPA guide table; unverified).
EXPANSION_FACTORS = {"80": Decimal("1.3"), "90": Decimal("1.5"), "95": Decimal("1.6")}

REF_KEYS = ("ref", "reference", "voucher", "voucher_no", "document", "doc_no", "invoice", "invoice_no", "id")
AMOUNT_KEYS = ("amount", "value", "debit", "amount_inr", "net_amount")
DATE_KEYS = ("date", "voucher_date", "doc_date", "txn_date")
DESC_KEYS = ("description", "narration", "particulars", "party", "details")


class SamplingError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _pick(header: list[str], keys: tuple[str, ...]) -> int | None:
    norm = [h.strip().lower().replace(" ", "_").replace(".", "") for h in header]
    for k in keys:
        if k in norm:
            return norm.index(k)
    return None


def _amount(raw: str) -> Decimal:
    s = (raw or "").strip().replace(",", "").replace("₹", "").replace(" ", "")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    if s.lower().endswith(("cr", "dr")):
        s = s[:-2]
    try:
        v = Decimal(s or "0")
    except InvalidOperation:
        raise SamplingError("invalid_amount", f"Amount {raw!r} is not a number") from None
    return -v if neg else v


def parse_population(data: bytes) -> dict[str, Any]:
    """CSV with a header row: a reference column and an amount column are required; date and description optional."""
    if not data:
        raise SamplingError("file_required", "Choose the population file (CSV)")
    if len(data) > MAX_BYTES:
        raise SamplingError("file_too_large", "The population file is larger than 5 MB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        raise SamplingError("empty_file", "The file is empty") from None
    ri, ai = _pick(header, REF_KEYS), _pick(header, AMOUNT_KEYS)
    di, ni = _pick(header, DATE_KEYS), _pick(header, DESC_KEYS)
    if ri is None or ai is None:
        raise SamplingError("columns_missing", "The first row needs a reference column (ref, voucher, invoice) and an amount column")
    rows: list[dict[str, Any]] = []
    total = Decimal(0)
    for line in reader:
        if not any(c.strip() for c in line):
            continue
        if len(rows) >= MAX_ROWS:
            raise SamplingError("too_many_rows", f"At most {MAX_ROWS} rows")
        cell = lambda j: (line[j].strip() if j is not None and j < len(line) else "")  # noqa: E731
        amt = _amount(cell(ai))
        rows.append({"i": len(rows), "ref": cell(ri)[:60], "date": cell(di)[:20], "description": cell(ni)[:200], "amount": str(amt)})
        total += abs(amt)
    if not rows:
        raise SamplingError("no_rows", "The file has a header but no rows")
    return {"rows": rows, "row_count": len(rows), "total_value": total, "sha256": hashlib.sha256(data).hexdigest()}


def _factor(table: dict[str, Decimal], confidence: Any) -> Decimal:
    key = str(confidence).rstrip("%").split(".")[0]
    if key not in table:
        raise SamplingError("invalid_confidence", f"Confidence is one of {', '.join(sorted(table))} (%)")
    return table[key]


def mus_size(book_value: Decimal, tolerable: Decimal, expected: Decimal = Decimal(0), confidence: Any = "95") -> dict[str, Any]:
    """Monetary-unit sample size: n = BV x CF / (TM - EM x EF), rounded up; interval = BV / n."""
    bv, tm, em = Decimal(str(book_value)), Decimal(str(tolerable)), Decimal(str(expected))
    cf, ef = _factor(CONFIDENCE_FACTORS, confidence), _factor(EXPANSION_FACTORS, confidence)
    if bv <= 0 or tm <= 0:
        raise SamplingError("invalid_parameters", "Book value and tolerable misstatement must be above zero")
    room = tm - em * ef
    if room <= 0:
        raise SamplingError("expected_too_high", "Expected misstatement x expansion factor must be below tolerable misstatement")
    n = int(math.ceil(bv * cf / room))
    interval = (bv / n).quantize(Decimal("0.01")) if n else Decimal(0)
    basis = (f"Monetary-unit: n = BV x CF / (TM - EM x EF) = {bv} x {cf} / ({tm} - {em} x {ef}) = {n}; "
             f"interval {interval}; confidence {str(confidence).rstrip('%')}%. {UNVERIFIED}")
    return {"size": n, "interval": str(interval), "confidence_factor": str(cf), "expansion_factor": str(ef), "basis": basis}


def attribute_size(tolerable_rate: Decimal, confidence: Any = "95", population: int | None = None) -> dict[str, Any]:
    """Attribute (tests of control / random or systematic selection) with zero expected deviations: n = CF / TDR,
    rounded up, capped at the population."""
    tdr = Decimal(str(tolerable_rate))
    if tdr > 1:  # given as a percentage
        tdr = tdr / 100
    if not (Decimal(0) < tdr < 1):
        raise SamplingError("invalid_parameters", "Tolerable deviation rate is between 0 and 100%")
    cf = _factor(CONFIDENCE_FACTORS, confidence)
    n = int(math.ceil(cf / tdr))
    if population is not None:
        n = min(n, population)
    basis = (f"Attribute, zero expected deviations: n = CF / TDR = {cf} / {tdr} = {n}"
             f"{' (capped at the population)' if population is not None and n == population else ''}; "
             f"confidence {str(confidence).rstrip('%')}%. {UNVERIFIED}")
    return {"size": n, "confidence_factor": str(cf), "basis": basis}


def new_seed() -> str:
    return str(secrets.randbelow(10**9))


def _seed_int(seed: str) -> int:
    s = str(seed).strip()
    if not s:
        raise SamplingError("seed_required", "A seed is required")
    if s.isdigit():
        return int(s)
    return int(hashlib.sha256(s.encode()).hexdigest()[:15], 16)


def select(rows: list[dict], method: str, size: int, seed: str = "", refs: list[str] | None = None,
           reason: str = "") -> list[dict]:
    """The selected rows, in population order. Deterministic for the same inputs."""
    n_pop = len(rows)
    if method == "judgemental":
        want = [r.strip() for r in (refs or []) if r and r.strip()]
        if not want:
            raise SamplingError("refs_required", "List the references you selected")
        by_ref = {r["ref"]: r for r in rows}
        missing = [r for r in want if r not in by_ref]
        if missing:
            raise SamplingError("unknown_refs", "Not in the population: " + ", ".join(missing[:10]))
        chosen = sorted({by_ref[r]["i"] for r in want})
        return [{"i": i, "ref": rows[i]["ref"], "amount": rows[i]["amount"], "reason": reason or "judgemental"} for i in chosen]
    if size < 1:
        raise SamplingError("invalid_size", "Sample size must be at least 1")
    if size > n_pop:
        raise SamplingError("size_above_population", f"Sample size {size} is larger than the population ({n_pop} rows)")
    rng = random.Random(_seed_int(seed))
    if method == "random":
        idx = sorted(rng.sample(range(n_pop), size))
        return [{"i": i, "ref": rows[i]["ref"], "amount": rows[i]["amount"], "reason": "random"} for i in idx]
    if method == "systematic":
        interval = n_pop / size
        start = rng.random() * interval
        idx = sorted({min(n_pop - 1, int(start + k * interval)) for k in range(size)})
        return [{"i": i, "ref": rows[i]["ref"], "amount": rows[i]["amount"], "reason": f"systematic, interval {interval:.2f}"} for i in idx]
    if method == "monetary_unit":
        amounts = [abs(Decimal(r["amount"])) for r in rows]
        total = sum(amounts, Decimal(0))
        if total <= 0:
            raise SamplingError("no_value", "The population has no monetary value")
        interval = total / size
        start = Decimal(str(rng.random())) * interval
        points = [start + k * interval for k in range(size)]
        out: list[dict] = []
        cum, p = Decimal(0), 0
        for i, a in enumerate(amounts):
            lo, cum = cum, cum + a
            hits = 0
            while p < len(points) and points[p] < cum:
                if points[p] >= lo:
                    hits += 1
                p += 1
            if hits:
                tag = "top stratum (above the interval)" if a >= interval else "monetary unit"
                out.append({"i": i, "ref": rows[i]["ref"], "amount": rows[i]["amount"], "reason": f"{tag}, {hits} hit(s)"})
        return out
    raise SamplingError("invalid_method", "Method is random, systematic, monetary_unit or judgemental")


def size_for(method: str, params: dict[str, Any], population: dict[str, Any]) -> dict[str, Any]:
    """Size and its basis: the calculator when the needed parameters are given, else the auditor's own `size`."""
    own = params.get("size")
    if method == "judgemental":
        return {"size": len(params.get("refs") or []), "basis": "Judgemental selection by the auditor (SA 530, non-statistical)."}
    if own not in (None, "", 0):
        return {"size": int(own), "basis": f"Size {int(own)} entered by the auditor ({params.get('size_reason') or 'no calculator used'})."}
    if method == "monetary_unit":
        if not params.get("tolerable_misstatement"):
            raise SamplingError("parameters_required", "Give the tolerable misstatement (or a size)")
        return mus_size(Decimal(str(population["total_value"])), Decimal(str(params["tolerable_misstatement"])),
                        Decimal(str(params.get("expected_misstatement") or 0)), params.get("confidence") or "95")
    if not params.get("tolerable_deviation_rate"):
        raise SamplingError("parameters_required", "Give the tolerable deviation rate (or a size)")
    return attribute_size(Decimal(str(params["tolerable_deviation_rate"])), params.get("confidence") or "95",
                          population=int(population["row_count"]))
