"""Amount in words, Indian numbering (lakh, crore): "ONE LAKH TWENTY THOUSAND RUPEES AND FIFTY PAISE ONLY"."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

_ONES = ["", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "TEN", "ELEVEN", "TWELVE",
         "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN", "SEVENTEEN", "EIGHTEEN", "NINETEEN"]
_TENS = ["", "", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY"]

CURRENCY_WORDS = {"INR": ("RUPEES", "PAISE"), "USD": ("DOLLARS", "CENTS"), "EUR": ("EUROS", "CENTS"),
                  "GBP": ("POUNDS", "PENCE"), "AED": ("DIRHAMS", "FILS")}


def _below_100(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else "")).strip()


def _below_1000(n: int) -> str:
    h, rest = divmod(n, 100)
    parts = []
    if h:
        parts.append(_ONES[h] + " HUNDRED")
    if rest:
        parts.append(_below_100(rest))
    return " ".join(parts)


def integer_words(n: int) -> str:
    if n == 0:
        return "ZERO"
    parts = []
    crore, n = divmod(n, 10_000_000)
    lakh, n = divmod(n, 100_000)
    thousand, n = divmod(n, 1000)
    if crore:
        parts.append(integer_words(crore) + " CRORE")
    if lakh:
        parts.append(_below_100(lakh) + " LAKH")
    if thousand:
        parts.append(_below_100(thousand) + " THOUSAND")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def amount_in_words(amount: Decimal, currency: str = "INR") -> str:
    major, minor = CURRENCY_WORDS.get(currency, (currency, "CENTS"))
    a = abs(Decimal(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole = int(a)
    frac = int((a - whole) * 100)
    out = f"{integer_words(whole)} {major}"
    if frac:
        out += f" AND {integer_words(frac)} {minor}"
    return out + " ONLY"
